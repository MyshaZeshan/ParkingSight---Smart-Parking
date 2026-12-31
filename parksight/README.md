# ParkSight

A phone web app that shows free and taken parking slots and gives directions to a free one.

A YOLO classification model, trained on PKLot in Google Colab (`train_parksight.ipynb`), looks at each slot in each image and answers `empty` or `occupied`. OpenCV reads the images. Flask serves the app.

## Set up (once)

Open this folder in VS Code, then in its terminal:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Run

```powershell
.venv\Scripts\python app.py
```

Open http://localhost:5000. The dashboard is at http://localhost:5000/dashboard. This replays one test day the model never saw during training, one photo every 10 seconds. Change the speed with `--interval 5`. It is a simulated live feed.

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

## Our own video

The page at http://localhost:5000/video shows a recorded video with tracked cars, search time, parking time, visit time, cars that left without parking, and traffic in the lanes.

1. Use a video seen from high up that shows the lanes and the slots. A small drone drift is corrected in the notebook. We use `parking videos/14285940_1920_1080_30fps.mp4`. Credit its source in the report.
2. Run `track_video.ipynb` on Google Colab (T4 GPU) and upload the video there. For a short clip, keep `PARKED_AFTER = 1.5`. For a video of several minutes, use 5.
3. Unpack `parksight_video.zip` into a folder named `video`, next to `app.py`. It holds `video.mp4` and `tracks.json`.
4. Mark the slots (S), lanes (L) and entrance area (E), then press Enter:

```powershell
.venv\Scripts\python mark_lot.py video/video.mp4 video/lot.json
```

5. The drawn map under the video comes from `make_video_map.py`. It fits our video only. For another video, change its rows, or the page shows no drawn map.
6. Start the app and open the page.

## Known limits

- In our 24 second video, 52 slots are marked. Nine slots in the marked rows are left out because YOLO lost the car parked in them.
- The slot model trained on PKLot does not work on our video: it called clearly empty slots occupied. The camera angle is very different.
- The moving arrow shows the planned route. It is not live GPS.
- The model was trained and tested on one camera. Accuracy on other car parks is unknown.
- PKLot photos are 5 minutes apart, so cars are not tracked. On those photos, search time and "left without parking" are not measured, and parking time is approximate.
- Tracking numbers from our own video are estimates. If the tracker loses a car, it is left out and counted as lost.
- Directions start at the entrance, not at the phone's position. The entrance and lanes were estimated from the photo.

Dataset: Almeida et al., *PKLot - A robust dataset for parking lot classification*, Expert Systems with Applications 42(11), 2015. CC BY 4.0.
