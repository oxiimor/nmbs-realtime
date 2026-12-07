"""
fetch_realtime.py - haalt de NMBS realtime TripUpdates (vertragingen) op
en bewaart elke momentopname lokaal als JSON.

Gebruik:
    python fetch_realtime.py                 # haalt 1 keer op
    python fetch_realtime.py --loop           # blijft elke 5 min ophalen
    python fetch_realtime.py --loop --interval 600   # om de 10 min

Vereist: je subscription key, ofwel in de omgevingsvariabele
NMBS_SUBSCRIPTION_KEY (zo werkt het in GitHub Actions),
ofwel in config.ini (zie config.ini.example).
Elke momentopname komt in data/realtime/<timestamp>.json terecht.
"""
import argparse
import configparser
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

API_URL = "https://api-management-opendata-production.azure-api.net/api/gtfs/feed/nmbssncb/rt/trip-update/"
OUTPUT_DIR = Path(__file__).parent / "data" / "realtime"


def load_api_key(config_path: str = "config.ini") -> str:
    # 1) in GitHub Actions komt de sleutel uit een geheime instelling (secret)
    key = os.environ.get("NMBS_SUBSCRIPTION_KEY")
    if key:
        return key.strip()
    # 2) op je laptop komt de sleutel uit config.ini
    config = configparser.ConfigParser()
    read = config.read(config_path)
    if not read:
        raise SystemExit(
            f"Kan '{config_path}' niet vinden. Kopieer config.ini.example naar "
            f"config.ini en vul je subscription key in."
        )
    return config["nmbs"]["subscription_key"]


def fetch_once(api_key: str) -> dict:
    response = requests.get(
        API_URL,
        params={"format": "json"},
        headers={"subscription-key": api_key},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def save_snapshot(data: dict) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = OUTPUT_DIR / f"{stamp}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def run_once(api_key: str) -> None:
    data = fetch_once(api_key)
    n_entities = len(data.get("entity", []))
    path = save_snapshot(data)
    print(f"[ok] {path.name}: {n_entities} trip updates opgeslagen")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.ini")
    parser.add_argument("--loop", action="store_true", help="blijf periodiek ophalen")
    parser.add_argument("--interval", type=int, default=300, help="seconden tussen ophalingen (default 300 = 5 min)")
    args = parser.parse_args()

    key = load_api_key(args.config)

    if not args.loop:
        run_once(key)
    else:
        print(f"Ophalen elke {args.interval} seconden. Stoppen met Ctrl+C.")
        while True:
            try:
                run_once(key)
            except requests.RequestException as e:
                print(f"[fout] ophalen mislukt: {e}")
            time.sleep(args.interval)
