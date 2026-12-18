"""Builds data/air.db from scratch: 5 stations, hourly readings for 7 days.

The numbers come from random.Random(SEED), SEED = 372103 (digits of my ID),
so every run gives exactly the same database.

    python scripts/seed.py            # default: 2026-12-01 .. 2026-12-07
    python scripts/seed.py --days 3
"""
import argparse
import math
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config as C  # noqa: E402
from app import db  # noqa: E402

STATIONS = [
    # code, city, lat, lon, base pm2.5 (industrial cities are dirtier)
    ("BAK-01", "Bakı", 40.4093, 49.8671, 22.0),
    ("SMQ-01", "Sumqayıt", 40.5897, 49.6686, 30.0),
    ("GNC-01", "Gəncə", 40.6828, 46.3606, 18.0),
    ("LNK-01", "Lənkəran", 38.7529, 48.8516, 12.0),
    ("SHK-01", "Şəki", 41.1919, 47.1706, 9.0),
]


def build(path: Path, start: datetime, days: int, seed: int) -> dict:
    rng = random.Random(seed)
    if path.exists():
        path.unlink()
    conn = db.connect(path)
    db.init_schema(conn)
    conn.executemany(
        "INSERT INTO stations (code, city, latitude, longitude) VALUES (?, ?, ?, ?)",
        [(code, city, lat, lon) for code, city, lat, lon, _ in STATIONS],
    )
    ids = {code: sid for sid, code in conn.execute("SELECT station_id, code FROM stations")}

    rows = []
    for code, _city, _lat, _lon, base_pm in STATIONS:
        temp_base = rng.uniform(3, 9)            # December, °C
        for h in range(days * 24):
            ts = start + timedelta(hours=h)
            daily = math.sin((ts.hour - 9) / 24 * 2 * math.pi)   # warmest around 15:00
            rush = 1.6 if ts.hour in (8, 9, 18, 19) else 1.0       # traffic peaks
            pm = max(1.0, rng.gauss(base_pm * rush, base_pm * 0.35))
            temp = temp_base + 4 * daily + rng.gauss(0, 1.2)
            hum = min(100.0, max(20.0, 75 - 12 * daily + rng.gauss(0, 6)))
            iso = ts.strftime("%Y-%m-%dT%H:%M:%SZ")
            rows += [
                (ids[code], "pm25", round(pm, 1), iso),
                (ids[code], "temperature", round(temp, 1), iso),
                (ids[code], "humidity", round(hum, 1), iso),
            ]
    conn.executemany(
        "INSERT INTO readings (station_id, sensor, value, measured_at) VALUES (?, ?, ?, ?)", rows
    )
    conn.commit()
    counts = {
        "stations": conn.execute("SELECT COUNT(*) FROM stations").fetchone()[0],
        "readings": conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0],
    }
    conn.close()
    return counts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-12-01")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--seed", type=int, default=C.SEED)
    a = ap.parse_args()
    start = datetime.fromisoformat(a.start).replace(tzinfo=timezone.utc)
    counts = build(C.DB_PATH, start, a.days, a.seed)
    print(f"seed={a.seed} db={C.DB_PATH.name} stations={counts['stations']} readings={counts['readings']}")


if __name__ == "__main__":
    main()
