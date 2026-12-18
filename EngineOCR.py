#!/usr/bin/env python3
import os
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# --- CONFIGURATION DES ZONES (1280x720) ---
# Format : (Nom, x, y, w, h, est_temps)
ZONES = [
    ("OEPE (sec)",              608,  25, 180, 88, True),
    ("OEPE (prod/cmd)",         579, 128, 160, 36, False),
    ("R2P (sec)",              1038,  25, 180, 88, True),
    ("R2P (prod/cmd)",         1004, 128, 160, 36, False),
    ("L1 Init",                 126, 348, 140, 52, True),
    ("L1 Assem",                126, 420, 140, 54, True),
    ("L2 Init",                 446, 348, 140, 52, True),
    ("L2 Assem",                446, 420, 140, 54, True),
    ("L3 Init",                 766, 348, 140, 52, True),
    ("L3 Assem",                766, 420, 140, 54, True),
    ("L4 Init",                1086, 348, 140, 52, True),
    ("L4 Assem",               1086, 420, 140, 54, True),
    ("KIOSK (sec)",              14, 640, 152, 44, True),
    ("CAISSE (sec)",            226, 640, 152, 44, True),
    ("DRIVE PIETON (sec)",      438, 640, 152, 44, True),
    ("CLICK&COLLECT (sec)",     650, 640, 152, 44, True),
    ("LAD (sec)",               862, 640, 152, 44, True),
    ("MC CAFE (sec)",          1074, 640, 152, 44, True),
]

TEMPLATES_DIR = "./templates_digits"
TEMPLATE_SIZE = (24, 36)  # Largeur x Hauteur normalisée pour chaque chiffre 0..9

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/roboto/RobotoCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)


def build_templates_if_missing(force=False):
    """Génère les modèles 0..9 normalisés à partir de la police système si absents."""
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
        resized = cv2.resize(crop, TEMPLATE_SIZE, interpolation=cv2.INTER_AREA)
        _, resized = cv2.threshold(resized, 127, 255, cv2.THRESH_BINARY)
        cv2.imwrite(os.path.join(TEMPLATES_DIR, f"{d}.png"), resized)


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
    """
    Isoler le texte quelle que soit sa couleur (vert, orange, rouge, noir)
    en mesurant la distance couleur par rapport au fond de la case.
    """
    crop = img_bgr[y:y + h, x:x + w].astype(np.float32)

    # Estimation robuste de la couleur du fond (médiane des pixels du bord droit/haut)
    bg_samples = np.concatenate([
        crop[:, -4:, :].reshape(-1, 3),
        crop[:2, :, :].reshape(-1, 3),
    ], axis=0)
    bg_color = np.median(bg_samples, axis=0)

    # Distance couleur maximale sur les 3 canaux B, G, R
    dist = np.max(np.abs(crop - bg_color), axis=2)
    dist_u8 = np.clip(dist, 0, 255).astype(np.uint8)

    # Seuillage automatique d'Otsu (adapte le seuil à chaque case)
    _, binary = cv2.threshold(dist_u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return binary


def isolate_digit_boxes(binary):
    """Détecte les chiffres et supprime automatiquement le suffixe ('sec' ou 'PRODUIT/CMD')."""
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for cnt in contours:
        bx, by, bw, bh = cv2.boundingRect(cnt)
        # Ignore le bruit et les liserés collés tout à gauche
        if bh >= 10 and bw >= 3 and bx > 1:
            boxes.append((bx, by, bw, bh))

    if not boxes:
        return []

    # Tri de gauche à droite
    boxes.sort(key=lambda b: b[0])

    # Filtre dynamique par hauteur : le premier chiffre sert de référence, on coupe dès que ça rétrécit
    ref_h = boxes[0][3]
    digit_boxes = []
    for b in boxes:
        if b[3] >= ref_h * 0.72:
            digit_boxes.append(b)
        else:
            break  # Dès qu'on rencontre 'sec' ou 'PRODUIT/CMD', on s'arrête

    return digit_boxes


def match_digit(digit_bin, templates):
    """Compare le chiffre binaire découpé aux 10 modèles 0..9."""
    resized = cv2.resize(digit_bin, TEMPLATE_SIZE, interpolation=cv2.INTER_AREA)
    _, resized = cv2.threshold(resized, 127, 255, cv2.THRESH_BINARY)

    best_digit = ""
    best_score = -1.0
    for d, tpl in templates.items():
        res = cv2.matchTemplate(resized, tpl, cv2.TM_CCOEFF_NORMED)
        score = float(res[0][0])
        if score > best_score:
            best_score = score
            best_digit = d
    return best_digit, best_score


def read_dashboard(img_path, debug_data=False):
    img = cv2.imread(img_path)
    if img is None:
        raise FileNotFoundError(f"Impossible de lire l'image : {img_path}")
    img = cv2.resize(img, (1280, 720))
    templates = load_templates()

    results = {}
    details = []

    for name, x, y, w, h, _ in ZONES:
        binary = extract_binary_zone(img, x, y, w, h)
        boxes = isolate_digit_boxes(binary)

        chars = []
        scores = []
        for (bx, by, bw, bh) in boxes:
            digit_crop = binary[by:by + bh, bx:bx + bw]
            ch, sc = match_digit(digit_crop, templates)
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
        print("Usage : ./engine_ocr.py <image.jpg> [sortie.txt]")
        sys.exit(1)

    img_in = sys.argv[1]
    out_txt = sys.argv[2] if len(sys.argv) > 2 else "sortie.txt"

    res = read_dashboard(img_in)
    lines = ["=== DASHBOARD (OpenCV Template Matching) ==="]
    for name, val in res.items():
        lines.append(f"{name} : {val}")

    output = "\n".join(lines) + "\n"
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write(output)
    print(output, end="")