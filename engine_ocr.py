#!/usr/bin/env python3
import os
import sys
import json
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

cv2.setNumThreads(1)

ZONES_FILE = "./zones.json"
TEMPLATES_DIR = "./templates_digits"
TEMPLATE_SIZE = (24, 36)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/roboto/RobotoCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)


def load_zones(json_path=ZONES_FILE):
    with open(json_path, "r", encoding="utf-8") as f:
        zones = json.load(f)
    return [z for z in zones if z.get("enabled", True)]


def normalize_to_canvas(bin_img, size=TEMPLATE_SIZE):
    """Redimensionne un chiffre en gardant son ratio et son anti-aliasing, centré sur un fond noir."""
    tw, th = size
    h, w = bin_img.shape[:2]
    scale = min(tw / max(w, 1), th / max(h, 1))
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    interp = cv2.INTER_LINEAR if scale > 1.0 else cv2.INTER_AREA
    resized = cv2.resize(bin_img, (nw, nh), interpolation=interp)

    canvas = np.zeros((th, tw), dtype=np.uint8)
    x_off = (tw - nw) // 2
    y_off = (th - nh) // 2
    canvas[y_off:y_off + nh, x_off:x_off + nw] = resized
    return canvas


def build_templates_if_missing(force=False):
    os.makedirs(TEMPLATES_DIR, exist_ok=True)
    if not force and all(os.path.exists(os.path.join(TEMPLATES_DIR, f"{d}.png")) for d in range(10)):
        return
    font = ImageFont.truetype(FONT_PATH, 80) if FONT_PATH else ImageFont.load_default()
    for d in range(10):
        img = Image.new("L", (120, 120), 0)
        draw = ImageDraw.Draw(img)
        draw.text((20, 10), str(d), fill=255, font=font)
        arr = np.array(img)
        _, thresh = cv2.threshold(arr, 127, 255, cv2.THRESH_BINARY)
        ys, xs = np.where(thresh > 0)
        crop = thresh[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        canvas = normalize_to_canvas(crop, TEMPLATE_SIZE)
        cv2.imwrite(os.path.join(TEMPLATES_DIR, f"{d}.png"), canvas)


def load_templates():
    build_templates_if_missing()
    templates = {}
    for d in range(10):
        path = os.path.join(TEMPLATES_DIR, f"{d}.png")
        tpl = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        if tpl is not None:
            templates[str(d)] = tpl
    return templates


def extract_binary_zone(img_bgr, x, y, w, h):
    """Fonctionne aussi bien sur fond clair (vert/orange/rouge/noir) que sur fond sombre (blanc)."""
    crop = img_bgr[y:y + h, x:x + w].astype(np.float32)
    bg_samples = np.concatenate([
        crop[:, -4:, :].reshape(-1, 3),
        crop[:2, :, :].reshape(-1, 3),
    ], axis=0)
    bg_color = np.median(bg_samples, axis=0)
    dist = np.max(np.abs(crop - bg_color), axis=2)
    dist_u8 = np.clip(dist, 0, 255).astype(np.uint8)
    _, binary = cv2.threshold(dist_u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return binary


def split_wide_box(binary, box, ref_h):
    """Coupe un bloc trop large (2 chiffres collés comme '11' ou '44') en deux."""
    bx, by, bw, bh = box
    if bw <= ref_h * 0.85:
        return [box]
    sub = binary[by:by + bh, bx:bx + bw]
    col_sums = np.sum(sub > 0, axis=0)
    start = max(1, int(bw * 0.25))
    end = min(bw - 1, int(bw * 0.75))
    split_rel = start + int(np.argmin(col_sums[start:end]))
    return [(bx, by, split_rel, bh), (bx + split_rel, by, bw - split_rel, bh)]


def isolate_digit_boxes(binary):
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    raw_boxes = []
    for cnt in contours:
        bx, by, bw, bh = cv2.boundingRect(cnt)
        if bh >= 10 and bw >= 3:
            raw_boxes.append((bx, by, bw, bh))
    if not raw_boxes:
        return []
    raw_boxes.sort(key=lambda b: b[0])
    ref_h = raw_boxes[0][3]
    filtered = []
    for b in raw_boxes:
        if b[3] >= ref_h * 0.72:
            filtered.append(b)
        else:
            break
    digit_boxes = []
    for b in filtered:
        digit_boxes.extend(split_wide_box(binary, b, ref_h))
    return digit_boxes


def match_digit(digit_bin, templates):
    canvas = normalize_to_canvas(digit_bin, TEMPLATE_SIZE)
    best_digit, best_score = "", -1.0
    for d, tpl in templates.items():
        res = cv2.matchTemplate(canvas, tpl, cv2.TM_CCOEFF_NORMED)
        score = float(res[0][0])
        if score > best_score:
            best_score = score
            best_digit = d
    return best_digit, best_score


def read_dashboard(img_path, debug_data=False, zones_path=ZONES_FILE):
    img = cv2.imread(img_path)
    if img is None:
        raise FileNotFoundError(f"Impossible de lire l'image : {img_path}")
    img = cv2.resize(img, (1280, 720))
    templates = load_templates()
    zones = load_zones(zones_path)

    results, details = {}, []
    for z in zones:
        name = z["name"]
        x, y, w, h = z["x"], z["y"], z["w"], z["h"]
        binary = extract_binary_zone(img, x, y, w, h)
        boxes = isolate_digit_boxes(binary)
        chars, scores = [], []
        for (bx, by, bw, bh) in boxes:
            ch, sc = match_digit(binary[by:by + bh, bx:bx + bw], templates)
            chars.append(ch)
            scores.append(sc)
        val = "".join(chars)
        results[name] = val
        if debug_data:
            details.append({
                "name": name,
                "rect": (x, y, w, h),
                "binary": binary,
                "boxes": boxes,
                "value": val,
                "scores": scores,
            })
    return (results, details) if debug_data else results


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage : ./engine_ocr.py <image.jpg> [sortie.txt] [zones.json]")
        sys.exit(1)
    img_in = sys.argv[1]
    out_txt = sys.argv[2] if len(sys.argv) > 2 else "sortie.txt"
    zones_in = sys.argv[3] if len(sys.argv) > 3 else ZONES_FILE

    res = read_dashboard(img_in, zones_path=zones_in)
    lines = ["=== DASHBOARD (OpenCV Template Matching) ==="]
    for name, val in res.items():
        lines.append(f"{name} : {val}")
    output = "\n".join(lines) + "\n"
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write(output)
    print(output, end="")