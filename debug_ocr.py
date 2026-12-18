#!/usr/bin/env python3
import sys
import cv2
import numpy as np
from engine_ocr import read_dashboard

if len(sys.argv) < 2:
    print("Usage : ./debug_ocr.py <image.jpg> [debug_out.png]")
    sys.exit(1)

img_in = sys.argv[1]
out_png = sys.argv[2] if len(sys.argv) > 2 else "debug_masked.png"

results, details = read_dashboard(img_in, debug_data=True)

canvas = np.zeros((720, 1280, 3), dtype=np.uint8)

print("=== DÉTAILS PAR ZONE ===")
for item in details:
    name = item["name"]
    x, y, w, h = item["rect"]
    binary = item["binary"]
    boxes = item["boxes"]
    val = item["value"]
    scores = item["scores"]

    # Colle la vue binaire de la zone sur le canvas de debug
    zone_bgr = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)
    for (bx, by, bw, bh) in boxes:
        cv2.rectangle(zone_bgr, (bx, by), (bx + bw, by + bh), (0, 255, 0), 1)
    canvas[y:y + h, x:x + w] = zone_bgr

    # Affiche la valeur et le score moyen au-dessus de la zone
    avg_score = (sum(scores) / len(scores)) if scores else 0.0
    label = f"{val} ({avg_score:.2f})"
    cv2.putText(canvas, label, (x, max(15, y - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 200, 255), 1, cv2.LINE_AA)

    print(f"{name:<22} | Lu: {val:<5} | Confiance: {[round(s, 2) for s in scores]}")

cv2.imwrite(out_png, canvas)
print(f"\nImage de debug enregistrée dans : {out_png}")