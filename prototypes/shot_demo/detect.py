"""Stage 1: per-frame detections.

Players and ball come from RF-DETR (COCO person / sports ball). Hoop and rim come from OWLv2
zero-shot on keyframes. Uses a GPU when one is present (Colab/Kaggle), else CPU.

Usage: python detect.py VIDEO OUT.json
"""

import json
import sys
import time

import cv2
import torch
from PIL import Image
from rfdetr import RFDETRMedium
from transformers import Owlv2ForObjectDetection, Owlv2Processor

TARGET_FPS = 30  # process at about 30 fps whatever the source rate
RIM_EVERY = 10  # OWLv2 on every 10th processed frame (3 per second)
PERSON, BALL = 1, 37  # COCO ids used by RF-DETR
QUERIES = [["basketball hoop", "basketball rim"]]
OWL_ID = "google/owlv2-base-patch16-ensemble"


def main(src: str, out_path: str) -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(max(1, torch.get_num_threads()))
    det = RFDETRMedium()
    proc = Owlv2Processor.from_pretrained(OWL_ID)
    owl = Owlv2ForObjectDetection.from_pretrained(OWL_ID).to(device).eval()

    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, round(fps / TARGET_FPS))
    frames, idx, k, t0 = [], 0, 0, time.time()
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if idx % step == 0:
            img = Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
            d = det.predict(img, threshold=0.25)
            rec = {"frame": idx, "t": idx / fps, "persons": [], "balls": [], "hoops": None}
            for box, cid, conf in zip(
                d.xyxy.tolist(), d.class_id.tolist(), d.confidence.tolist(), strict=True
            ):
                if cid == PERSON:
                    rec["persons"].append([*box, conf])
                elif cid == BALL:
                    rec["balls"].append([*box, conf])
            if k % RIM_EVERY == 0:
                inp = proc(text=QUERIES, images=img, return_tensors="pt").to(device)
                with torch.no_grad():
                    out = owl(**inp)
                s = max(img.size)  # OWLv2 pads to a square
                r = proc.post_process_grounded_object_detection(
                    out, threshold=0.1, target_sizes=torch.tensor([[s, s]], device=device)
                )[0]
                rec["hoops"] = [
                    [*b.tolist(), float(c), QUERIES[0][int(lab)]]
                    for b, c, lab in zip(r["boxes"], r["scores"], r["labels"], strict=True)
                ]
            frames.append(rec)
            k += 1
            if k % 100 == 0:
                print(f"{k} frames, {time.time() - t0:.0f}s", flush=True)
        idx += 1
    meta = {"src_fps": fps, "step": step, "width": int(cap.get(3)), "height": int(cap.get(4))}
    with open(out_path, "w") as fh:
        json.dump({**meta, "frames": frames}, fh)
    print("done", k, f"{time.time() - t0:.0f}s on {device}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
