"""ParkSight web app. Open http://localhost:5000 after starting it.

python app.py                          replay the unseen PKLot test day
python app.py --video my.mp4 --lot my_lot.json    use a video (or a camera number or URL)
python app.py --test                   fake cars
Add --phone to open it to phones on the same Wi-Fi.
"""
import argparse
import threading
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request, send_file

import lot as lots
import test_data
import tracking
from feed import Feed, is_live, photo_frames, video_frames
from routing import Router
from slots import SlotModel
from store import Store

HERE = Path(__file__).parent
VIDEO = HERE / "video"
PARKED_AT_MOST = 12 * 3600  # seconds, in case someone never presses "I have left"


def create_app(store, lot, plan=None, feed=None, hold=600):
    """lot is drawn over the photo. plan is an optional drawing from above.
    hold is how many seconds a reservation lasts."""
    app = Flask(__name__)
    routers = {"photo": Router(lot)}
    if plan:
        routers["plan"] = Router(plan)
    router = routers.get("plan", routers["photo"])  # decides nearest slot and steps

    def user():
        """A random code the page makes for itself. There are no accounts."""
        code = request.headers.get("X-User", "")
        return code if code.isalnum() and len(code) <= 64 else None

    def place():
        """Reservations are kept apart for the main page and the video page."""
        name = request.args.get("place", "lot")
        return name if name in ("lot", "video") else abort(404)

    def held(name):
        # Other users only learn that a slot is reserved, not who reserved it.
        found, me = store.reservations(name), user()
        others = {slot: parked for slot, (who, _, parked) in found.items() if who != me}
        return {"reserved": [slot for slot, parked in others.items() if not parked],
                "parked": [slot for slot, parked in others.items() if parked],
                "mine": next(({"slot": slot, "left": left, "parked": parked}
                              for slot, (who, left, parked) in found.items() if who == me), None)}

    @app.after_request
    def no_cache(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def index():
        return send_file(HERE / "static" / "index.html")

    @app.get("/dashboard")
    def dashboard():
        return send_file(HERE / "static" / "dashboard.html")

    @app.get("/video")
    def video_page():
        return send_file(HERE / "static" / "video.html")

    @app.get("/video.mp4")
    def video_file():
        file = VIDEO / "video.mp4"
        return send_file(file) if file.exists() else abort(404)

    @app.get("/api/video")
    def video_report():
        problem = tracking.ready(VIDEO)
        return (jsonify(problem=problem), 404) if problem else send_file(VIDEO / "report.json")

    @app.get("/api/report")
    def report():
        """The full-day figures written by analyze.py."""
        file = HERE / "report.json"
        return send_file(file) if file.exists() else abort(404)

    @app.get("/api/lot")
    def get_lot():
        return jsonify(photo=lot, plan=plan)

    @app.get("/api/state")
    def state():
        return jsonify(**store.state(), **held("lot"))

    @app.get("/api/reservations")
    def reservations():
        return jsonify(held(place()))

    @app.post("/api/reserve")
    def reserve():
        data, me, where = request.get_json(silent=True), user(), place()
        slot = data.get("slot") if isinstance(data, dict) else None
        if me is None or not isinstance(slot, str):
            abort(400)
        if where == "lot":
            known = router.slots
        elif (VIDEO / "lot.json").exists():
            known = [s["id"] for s in lots.load(VIDEO / "lot.json")["slots"]]
        else:
            known = []
        if slot not in known:
            abort(404)
        if not store.reserve(slot, me, hold, where):
            return jsonify(error="taken"), 409
        return jsonify(slot=slot, left=hold, parked=False)

    @app.post("/api/arrive")
    def arrive():
        me = user()
        if me is None:
            abort(400)
        if not store.arrive(me, PARKED_AT_MOST, place()):
            return jsonify(error="no reservation"), 409
        return jsonify(ok=True)

    @app.delete("/api/reserve")
    def cancel():
        me = user()
        if me is None:
            abort(400)
        store.cancel(me, place())
        return jsonify(ok=True)

    @app.get("/api/route")
    def route():
        """?slot=1 for that slot, or no slot for the nearest free one."""
        slots, me = store.state()["slots"], user()
        for name, (who, *_) in store.reservations().items():
            if who != me:
                slots[name] = True  # not available to this user
        slot = request.args.get("slot")
        if slot is not None:
            if slot not in router.slots:
                abort(404)
            if slots.get(slot, True):
                return jsonify(error="taken"), 409
        else:
            slot = router.nearest([s for s, taken in slots.items()
                                   if not taken and s in router.slots])
            if slot is None:
                return jsonify(error="full"), 409
        found = router.route(slot)
        if not found:
            return jsonify(error="unreachable"), 409
        paths = {}
        for view, r in routers.items():
            path = r.route(slot)
            paths[view] = path[0] if path else []
        return jsonify(slot=slot, steps=found[1], paths=paths)

    @app.get("/frame.jpg")
    def frame():
        if feed is None or feed.jpeg is None:
            abort(404)
        return Response(feed.jpeg, mimetype="image/jpeg")

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--test", action="store_true", help="use fake cars")
    parser.add_argument("--video", help="video file, camera number or stream URL")
    parser.add_argument("--photos", default=HERE / "model" / "demo_day")
    parser.add_argument("--lot", default=HERE / "lot.json")
    parser.add_argument("--interval", type=float, help="seconds between readings (default: 10 for photos, 1 for video)")
    parser.add_argument("--hold", type=float, default=10, help="minutes a reservation lasts (default: 10)")
    parser.add_argument("--phone", action="store_true", help="allow the local network")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()

    # my_lot.json may have a drawing next to it, called my_lot.plan.json.
    plan_file = Path(args.lot).with_suffix(".plan.json")
    plan = lots.load(plan_file) if plan_file.exists() else None
    store, lot = Store(HERE / f"parksight-{args.port}.db"), lots.load(args.lot)
    if args.test:
        feed = None
        job = threading.Thread(target=test_data.run, daemon=True,
                               args=(store, [s["id"] for s in lot["slots"]]))
    else:
        frames = (video_frames(args.video, args.interval or 1) if args.video
                  else photo_frames(args.photos, args.interval or 10))
        feed = Feed(store, lot, SlotModel(HERE / "model" / "parksight.onnx"), frames,
                    readings_needed=3 if args.video else 1,
                    recorded=not (args.video and is_live(args.video)))
        job = threading.Thread(target=feed.run, daemon=True)
    job.start()
    create_app(store, lot, plan, feed, args.hold * 60).run(host="0.0.0.0" if args.phone else "127.0.0.1",
                                     port=args.port, threaded=True)
