#!/usr/bin/env python3
import os
import sys
import json
import time
import logging
import subprocess
from datetime import datetime, timezone
import cv2

# Import de ton moteur OCR existant
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine_ocr import read_dashboard

# ================= CONFIGURATION =================
BASE_DIR = "/home/raksuskal/McdoOpenCVMark"   # Ajuste si différent sur le Pi
REPO_DIR = "/home/raksuskal/oat-data-repo"    # Chemin de ton repo Git local
JSON_LATEST = os.path.join(REPO_DIR, "latest.json")
JSON_HISTORY = os.path.join(REPO_DIR, "history.json")
TEMP_FRAME = "/tmp/oat_frame.jpg"             # /tmp est en RAM sur beaucoup de configs (préserve la carte SD)
ZONES_FILE = os.path.join(BASE_DIR, "zones.json")
LOG_FILE = os.path.join(BASE_DIR, "worker_oat.log")

CAMERA_INDEX = 0          # /dev/video0 (ton frame grabber HDMI -> USB)
MAX_HISTORY = 500         # Garde les 500 dernières mesures (~4.5 jours à 13 min)
# =================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)


def capture_frame(output_path=TEMP_FRAME, cam_idx=CAMERA_INDEX):
    """Capture une frame propre depuis le frame grabber USB."""
    cap = cv2.VideoCapture(cam_idx, cv2.CAP_V4L2)
    if not cap.isOpened():
        raise RuntimeError(f"Impossible d'ouvrir le frame grabber (/dev/video{cam_idx})")

    try:
        # On demande du 1280x720 si supporté
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        # On lit et jette 5 frames pour vider le buffer et laisser l'auto-exposition se stabiliser
        ret, frame = False, None
        for _ in range(5):
            ret, frame = cap.read()
            time.sleep(0.1)

        if not ret or frame is None:
            raise RuntimeError("Frame vide reçue depuis le frame grabber")

        cv2.imwrite(output_path, frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        logging.info("Frame capturée avec succès.")
    finally:
        cap.release()


def write_json_atomic(filepath, data):
    """Écriture atomique pour éviter un JSON corrompu en cas de coupure de courant."""
    tmp_path = f"{filepath}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, filepath)


def update_json_files(ocr_results):
    """Met à jour latest.json et ajoute l'entrée à history.json."""
    os.makedirs(REPO_DIR, exist_ok=True)
    now = datetime.now(timezone.utc).astimezone()

    payload = {
        "timestamp": now.isoformat(timespec="seconds"),
        "date": now.strftime("%Y-%m-%d"),
        "heure": now.strftime("%H:%M:%S"),
        "data": ocr_results,
    }

    # 1. latest.json
    write_json_atomic(JSON_LATEST, payload)

    # 2. history.json
    history = []
    if os.path.exists(JSON_HISTORY):
        try:
            with open(JSON_HISTORY, "r", encoding="utf-8") as f:
                history = json.load(f)
                if not isinstance(history, list):
                    history = []
        except Exception as e:
            logging.warning(f"history.json illisible ({e}), réinitialisation.")
            history = []

    history.append(payload)
    if len(history) > MAX_HISTORY:
        history = history[-MAX_HISTORY:]

    write_json_atomic(JSON_HISTORY, history)
    logging.info("Fichiers JSON mis à jour.")


def git_run(args, timeout=30):
    """Exécute une commande git avec timeout strict."""
    return subprocess.run(
        ["git", "-C", REPO_DIR] + args,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def git_push_changes():
    """Commit et push vers GitHub de façon résiliente."""
    # Vérifie s'il y a des changements
    st = git_run(["status", "--porcelain"])
    if st.returncode != 0:
        raise RuntimeError(f"git status failed: {st.stderr.strip()}")
    if not st.stdout.strip():
        logging.info("Aucun changement à envoyer sur GitHub.")
        return

    git_run(["add", "latest.json", "history.json"])
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    commit = git_run(["commit", "-m", f"Auto-update OAT data {ts}"])
    if commit.returncode != 0 and "nothing to commit" not in commit.stdout.lower():
        raise RuntimeError(f"git commit failed: {commit.stderr.strip()}")

    # Pull rebase avant push pour éviter les conflits si tu modifies le repo ailleurs
    pull = git_run(["pull", "--rebase", "origin", "main"], timeout=30)
    if pull.returncode != 0:
        logging.warning(f"git pull --rebase avertissement: {pull.stderr.strip()}")

    push = git_run(["push", "origin", "main"], timeout=45)
    if push.returncode != 0:
        raise RuntimeError(f"git push failed: {push.stderr.strip()}")

    logging.info("Push GitHub réussi.")


def main():
    start = time.time()
    try:
        capture_frame()
        results = read_dashboard(TEMP_FRAME, zones_path=ZONES_FILE)
        update_json_files(results)
        git_push_changes()
        elapsed = time.time() - start
        logging.info(f"Cycle terminé avec succès en {elapsed:.2f}s.")
    except Exception as e:
        logging.error(f"Erreur durant le cycle : {e}", exc_info=True)
        # On sort proprement avec code 1 pour que systemd sache qu'il y a eu un souci
        sys.exit(1)
    finally:
        # Nettoyage du fichier temporaire
        if os.path.exists(TEMP_FRAME):
            try:
                os.remove(TEMP_FRAME)
            except OSError:
                pass


if __name__ == "__main__":
    main()