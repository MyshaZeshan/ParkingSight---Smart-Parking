"""Compare the model with the labels of the demo day: python check_model.py"""
from pathlib import Path

import cv2

from slots import SlotModel, read_labels

HERE = Path(__file__).parent

if __name__ == "__main__":
    model = SlotModel(HERE / "model" / "parksight.onnx")
    right = false_free = false_taken = 0
    for photo in sorted((HERE / "model" / "demo_day").glob("*.jpg")):
        image = cv2.imread(str(photo))
        for slot, (truth, points) in read_labels(photo.with_suffix(".xml")).items():
            if truth is None:
                continue
            guess = model.occupied_chance(image, points) > 0.5
            right += guess == truth
            if guess != truth:
                false_free += truth
                false_taken += guess
                print("wrong:", photo.name, "slot", slot, "is", "occupied" if truth else "empty")
    total = right + false_free + false_taken
    print(f"{right} of {total} slots correct ({right / total:.2%}). "
          f"Wrongly free: {false_free}. Wrongly taken: {false_taken}.")
