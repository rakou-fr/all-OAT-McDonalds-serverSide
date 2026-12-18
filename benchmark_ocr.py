#!/usr/bin/env python3
import os
import sys
import json
import random
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE_IMAGE = "./image/imageHD.png"
ENGINE_SCRIPT = "./engine_ocr.py"
TEST_DIR = "./tests_synthetiques"
NB_IMAGES = int(sys.argv[1]) if len(sys.argv) > 1 else 10

os.makedirs(TEST_DIR, exist_ok=True)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/roboto/RobotoCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)

def get_font(size):
    return ImageFont.truetype(FONT_PATH, size) if FONT_PATH else ImageFont.load_default()

COLOR_GREEN  = (46, 158, 91)    # <= 60s
COLOR_ORANGE = (230, 126, 34)   # > 60s et <= 180s
COLOR_RED    = (220, 53, 69)    # > 180s
COLOR_DARK   = (50, 55, 60)     # texte foncé (prod/cmd du haut)
COLOR_WHITE  = (245, 245, 245)  # texte clair sur fond sombre (sandwichs + prod/cmd du bas)

FIELDS = [
    # --- HAUT ---
    ("OEPE (sec)",               (608,  25, 180, 88), 68, " sec",         COLOR_GREEN, (15, 250)),
    ("OEPE (prod/cmd)",          (579, 128, 160, 36), 28, " PRODUIT/CMD", COLOR_DARK,  (1, 69)),
    ("R2P (sec)",                (1038, 25, 180, 88), 68, " sec",         COLOR_GREEN, (15, 250)),
    ("R2P (prod/cmd)",           (1004, 128, 160, 36), 28, " PRODUIT/CMD", COLOR_DARK, (1, 69)),

    # --- LIGNES L1 à L4 ---
    ("L1 Sandwichs",             (8,   300,  36, 32), 24, "",             COLOR_WHITE, (0, 9)),
    ("L1 Init",                  (126, 348, 140, 52), 42, " sec",         COLOR_GREEN, (5, 220)),
    ("L1 Assem",                 (126, 420, 140, 54), 42, " sec",         COLOR_GREEN, (5, 220)),

    ("L2 Sandwichs",             (328, 300,  36, 32), 24, "",             COLOR_WHITE, (0, 9)),
    ("L2 Init",                  (446, 348, 140, 52), 42, " sec",         COLOR_GREEN, (5, 220)),
    ("L2 Assem",                 (446, 420, 140, 54), 42, " sec",         COLOR_GREEN, (5, 220)),

    ("L3 Sandwichs",             (648, 300,  36, 32), 24, "",             COLOR_WHITE, (0, 9)),
    ("L3 Init",                  (766, 348, 140, 52), 42, " sec",         COLOR_GREEN, (5, 220)),
    ("L3 Assem",                 (766, 420, 140, 54), 42, " sec",         COLOR_GREEN, (5, 220)),

    ("L4 Sandwichs",             (968, 300,  36, 32), 24, "",             COLOR_WHITE, (0, 9)),
    ("L4 Init",                  (1086, 348, 140, 52), 42, " sec",        COLOR_GREEN, (5, 220)),
    ("L4 Assem",                 (1086, 420, 140, 54), 42, " sec",        COLOR_GREEN, (5, 220)),

    # --- CANAUX DU BAS ---
    ("KIOSK (prod/cmd)",         (12,  602, 140, 28), 20, " PRODUIT/CMD", COLOR_WHITE, (1, 69)),
    ("KIOSK (sec)",              (14,  640, 152, 44), 36, " sec",         COLOR_GREEN, (10, 240)),

    ("CAISSE (prod/cmd)",        (224, 602, 140, 28), 20, " PRODUIT/CMD", COLOR_WHITE, (1, 69)),
    ("CAISSE (sec)",             (226, 640, 152, 44), 36, " sec",         COLOR_GREEN, (10, 240)),

    ("DRIVE PIETON (prod/cmd)",  (436, 602, 140, 28), 20, " PRODUIT/CMD", COLOR_WHITE, (1, 69)),
    ("DRIVE PIETON (sec)",       (438, 640, 152, 44), 36, " sec",         COLOR_GREEN, (10, 240)),

    ("CLICK&COLLECT (prod/cmd)", (648, 602, 140, 28), 20, " PRODUIT/CMD", COLOR_WHITE, (1, 69)),
    ("CLICK&COLLECT (sec)",      (650, 640, 152, 44), 36, " sec",         COLOR_GREEN, (10, 240)),

    ("LAD (prod/cmd)",           (860, 602, 140, 28), 20, " PRODUIT/CMD", COLOR_WHITE, (1, 69)),
    ("LAD (sec)",                (862, 640, 152, 44), 36, " sec",         COLOR_GREEN, (10, 240)),

    ("MC CAFE (prod/cmd)",       (1072, 602, 140, 28), 20, " PRODUIT/CMD", COLOR_WHITE, (1, 69)),
    ("MC CAFE (sec)",            (1074, 640, 152, 44), 36, " sec",         COLOR_GREEN, (10, 240)),
]

def is_time_field(name):
    return ("(sec)" in name) or ("Init" in name) or ("Assem" in name)

def get_dynamic_color(name, int_val, default_color):
    if not is_time_field(name):
        return default_color
    if int_val > 180:
        return COLOR_RED
    if int_val > 60:
        return COLOR_ORANGE
    return COLOR_GREEN

def generate_image(idx):
    img = Image.open(BASE_IMAGE).convert("RGB").resize((1280, 720))
    draw = ImageDraw.Draw(img)
    truth = {}

    for name, (x, y, w, h), fsize, suffix, default_color, (vmin, vmax) in FIELDS:
        int_val = random.randint(vmin, vmax)
        val = str(int_val)
        truth[name] = val
        color = get_dynamic_color(name, int_val, default_color)

        bg_color = img.getpixel((min(x + w - 4, 1279), min(y + h // 2, 719)))
        draw.rectangle([x, y, x + w, y + h], fill=bg_color)

        font_main = get_font(fsize)
        draw.text((x + 2, y + 2), val, fill=color, font=font_main)

        if suffix:
            bbox = draw.textbbox((x + 2, y + 2), val, font=font_main)
            text_w = bbox[2] - bbox[0]
            sub_size = max(10, int(fsize * 0.45))
            font_sub = get_font(sub_size)
            y_sub = y + 2 + int(fsize * 0.45)
            draw.text((x + 2 + text_w + 4, y_sub), suffix.strip(), fill=color, font=font_sub)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.35))
    out_img = os.path.join(TEST_DIR, f"synth_{idx:03d}.jpg")
    img.save(out_img, "JPEG", quality=88)
    return out_img, truth

def parse_ocr_output(txt_path):
    detected = {}
    with open(txt_path, "r", encoding="utf-8") as f:
        for line in f:
            if ":" in line and not line.startswith("==="):
                k, v = line.split(":", 1)
                detected[k.strip()] = v.strip()
    return detected

print(f"Génération et test de {NB_IMAGES} images synthétiques...")
dataset = {}
stats = {f[0]: {"ok": 0, "total": 0, "erreurs": []} for f in FIELDS}
total_ok = total_checks = temps_ok = temps_checks = 0

for i in range(1, NB_IMAGES + 1):
    img_path, truth = generate_image(i)
    dataset[img_path] = truth
    out_txt = os.path.join(TEST_DIR, f"sortie_{i:03d}.txt")

    subprocess.run(["python3", ENGINE_SCRIPT, img_path, out_txt], check=True, stdout=subprocess.DEVNULL)
    detected = parse_ocr_output(out_txt)

    img_errors = 0
    for field_name, expected_val in truth.items():
        got_val = detected.get(field_name, "")
        est_temps = is_time_field(field_name)

        stats[field_name]["total"] += 1
        total_checks += 1
        if est_temps:
            temps_checks += 1

        if got_val == expected_val:
            stats[field_name]["ok"] += 1
            total_ok += 1
            if est_temps:
                temps_ok += 1
        else:
            img_errors += 1
            stats[field_name]["erreurs"].append((f"synth_{i:03d}.jpg", expected_val, got_val))

    print(f"  [{i}/{NB_IMAGES}] {os.path.basename(img_path)} -> {len(truth) - img_errors}/{len(truth)} OK")

with open(os.path.join(TEST_DIR, "ground_truth.json"), "w", encoding="utf-8") as jf:
    json.dump(dataset, jf, indent=2, ensure_ascii=False)

taux_temps = (temps_ok / temps_checks * 100) if temps_checks else 0
taux_global = (total_ok / total_checks * 100) if total_checks else 0

print("\n" + "=" * 66)
print(f"TAUX TEMPS UNIQUEMENT (sans prod/cmd ni sandwichs) : {temps_ok}/{temps_checks} ({taux_temps:.2f} %)")
print(f"TAUX GLOBAL (AVEC TOUT)                            : {total_ok}/{total_checks} ({taux_global:.2f} %)")
print("=" * 66)
print(f"{'CHAMP':<26} | {'PRÉCISION':<10} | {'EXEMPLES ERREURS (Attendu -> Lu)'}")
print("-" * 66)
for field_name, s in stats.items():
    pct = (s["ok"] / s["total"]) * 100
    err_str = ", ".join([f"{e[1]}->{e[2] or 'VIDE'}" for e in s["erreurs"][:3]])
    print(f"{field_name:<26} | {pct:6.1f} %   | {err_str}")