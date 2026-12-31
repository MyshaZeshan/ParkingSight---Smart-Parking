# ParkSight

A computer vision project for smart parking. It finds free and taken parking slots, guides the driver to the nearest free slot, and shows parking statistics. It is a web app, so it also opens on a phone.

## What it does

- **Slot map:** shows free and taken slots, with directions and a moving arrow to the nearest free one.
- **Video page:** tracks cars in a recorded video and updates the slots as cars park and leave.
- **Reservations:** a user can reserve a slot, so the app does not send other users there.
- **Dashboard:** peak hours, demand, turnover and parking time for one day.

## How it works

| Part | Method |
|---|---|
| Slot map | A YOLO11 classification model that we trained on PKLot photos (`train_parksight.ipynb`). It looks at each slot and answers `empty` or `occupied`. |
| Video page | A ready-made YOLO11 detection model finds the cars and ByteTrack follows them (`track_video.ipynb`). A slot is taken when a tracked car stays in it. |
| Directions | Dijkstra's shortest path along the lanes |
| Web app | Python, Flask, OpenCV and SQLite |

## Results

The slot model got 6,836 of 6,837 slots right (99.99%) on 7 test days that it did not see in training. Always guessing the more common answer gets 63.96%. The test days come from the same camera as the training days, so expect lower accuracy on other car parks.

## Set up (once)

You need Python 3 and Git. The commands are for Windows PowerShell.

```powershell
git clone https://github.com/MyshaZeshan/ParkingSight---Smart-Parking.git
cd ParkingSight---Smart-Parking\parksight
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Run

```powershell
.venv\Scripts\python app.py
```

| Page | Address |
|---|---|
| Slot map | http://localhost:5000 |
| Video page | http://localhost:5000/video |
| Dashboard | http://localhost:5000/dashboard |

The slot map replays one test day that the model never saw during training, one photo every 10 seconds. It is a simulated live feed. Change the speed with `--interval 5`.

Run these in the `parksight` folder. Put `.venv\Scripts\python` before each of these:

| Command | What it does |
|---|---|
| `app.py --phone` | Also opens the app to phones on the same Wi-Fi, at `http://<laptop IP>:5000` |
| `app.py --video my.mp4 --lot my_lot.json` | Uses a video, camera number or stream URL |
| `mark_lot.py my.mp4 my_lot.json` | Marks slots and lanes for a new video, once per camera position |
| `check_model.py` | Compares the model with the labels of the demo day |
| `analyze.py` | Rebuilds the dashboard figures (`report.json`) from the demo day |
| `app.py --test` | Fake cars. Never report these numbers |

## Reservations

Choose a free slot and press **Reserve**. The slot turns yellow for everyone else, and the app does not send them there. It ends when a car parks in the slot, when the user cancels, or after 10 minutes. Change the time with `--hold 5`. To show it, open the page in two new browser tabs: each tab counts as one user.

After you reserve, the arrow drives to the slot once, in 15 seconds. When it arrives, the slot turns red and counts as parked until you press **I have left**, the camera sees a car there, or 12 hours pass. This arrival is simulated. A real version would use the phone's location or the camera. Restarting the app clears all reservations.

There are no accounts. A driver who does not use the app can still take a reserved slot, and the camera cannot tell who parked. On the video page every tab plays the video at its own time.

## The video page

It shows a recorded video with tracked cars, search time, parking time, visit time, cars that left without parking, and traffic in the lanes. The included clip is only 24 seconds long, so search, parking and visit times stay empty. The tracking was done in advance, not live.

To use another video:

1. Use a video seen from high up that shows the lanes and the slots. A small drone drift is corrected in the notebook.
2. Run `track_video.ipynb` on Google Colab (T4 GPU) and upload the video there. For a short clip, keep `PARKED_AFTER = 1.5`. For a video of several minutes, use 5.
3. Unpack `parksight_video.zip` into a folder named `video`, next to `app.py`. It holds `video.mp4` and `tracks.json`.
4. Mark the slots (S), lanes (L) and entrance area (E), then press Enter:

```powershell
.venv\Scripts\python mark_lot.py video/video.mp4 video/lot.json
```

5. The drawn map under the video comes from `make_video_map.py`. It fits the included video only. For another video, change its rows, or the page shows no drawn map.
6. Start the app and open the page.

## Known limits

- In the 24 second video, 52 slots are marked. Nine slots in the marked rows are left out because YOLO lost the car parked in them.
- The slot model trained on PKLot does not work on this video: it called clearly empty slots occupied. The camera angle is very different.
- The moving arrow shows the planned route. It is not live GPS.
- The model was trained and tested on one camera. Accuracy on other car parks is unknown.
- PKLot photos are 5 minutes apart, so cars are not tracked. On those photos, search time and "left without parking" are not measured, and parking time is approximate.
- Tracking numbers from the video are estimates. If the tracker loses a car, it is left out and counted as lost.
- Directions start at the entrance, not at the phone's position. The entrance and lanes were estimated from the photo.

## Credits

- **PKLot dataset:** Almeida et al., *PKLot - A robust dataset for parking lot classification*, Expert Systems with Applications 42(11), 2015. CC BY 4.0. The photos in `model/demo_day` come from it.
- **Parking video:** by David Pickup via [Pexels](https://www.pexels.com), under the [Pexels License](https://www.pexels.com/license/). Original file: `14285940_1920_1080_30fps.mp4`. We steadied the picture and cropped its edges.
- **YOLO11:** Ultralytics, https://github.com/ultralytics/ultralytics
- **ByteTrack:** Zhang et al., *ByteTrack: Multi-Object Tracking by Associating Every Detection Box*, ECCV 2022.
