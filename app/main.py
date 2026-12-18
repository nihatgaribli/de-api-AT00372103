"""Air-quality API: stations and hourly sensor readings in SQLite.

    uvicorn app.main:app --port 8000        # Swagger UI: http://localhost:8000/docs

Read endpoints are open. Write endpoints (POST / PUT / PATCH / DELETE) need the
header  X-API-Key: <API_KEY>  (see app/config.py).
"""
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response, status
from pydantic import ValidationError

from app import config as C
from app import db
from app.models import DailyStat, Page, Reading, ReadingIn, ReadingUpdate, Sensor, Station, StationIn

Conn = Annotated[sqlite3.Connection, Depends(db.get_conn)]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    conn = db.connect()
    db.init_schema(conn)      # CREATE ... IF NOT EXISTS: safe on every start
    conn.close()
    yield


app = FastAPI(
    title="Air-quality API (AT00372103)",
    version="1.0.0",
    description="Stations and hourly pm2.5 / temperature / humidity readings. "
    "Nihat Garibli, M656a4, Data Engineering With Python (AzTU).",
    lifespan=lifespan,
)


@app.middleware("http")
async def timing(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time-ms"] = f"{(time.perf_counter() - t0) * 1000:.1f}"
    return response


def require_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
    if x_api_key != C.API_KEY:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing or wrong X-API-Key")


Auth = Depends(require_key)


def day_bounds(start: date | None, end: date | None) -> tuple[str, str]:
    """[start 00:00, end+1 00:00) as ISO text; 'end' is inclusive for the user."""
    lo = f"{start.isoformat()}T00:00:00Z" if start else "0000"
    hi = f"{(end + timedelta(days=1)).isoformat()}T00:00:00Z" if end else "9999"
    return lo, hi


# --- general -----------------------------------------------------------------------

@app.get("/", tags=["general"])
def root():
    return {"api": app.title, "student_id": C.STUDENT_ID, "docs": "/docs"}


@app.get("/health", tags=["general"])
def health(conn: Conn):
    n = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
    return {"status": "ok", "db": C.DB_PATH.name, "readings": n}


# --- stations ----------------------------------------------------------------------

@app.get("/stations", response_model=list[Station], tags=["stations"])
def list_stations(conn: Conn, city: str | None = None):
    sql = "SELECT * FROM stations"
    args: list = []
    if city:
        sql += " WHERE city = ?"
        args.append(city)
    return [dict(r) for r in conn.execute(sql + " ORDER BY station_id", args)]


@app.get("/stations/{station_id}", response_model=Station, tags=["stations"])
def get_station(station_id: int, conn: Conn):
    row = conn.execute("SELECT * FROM stations WHERE station_id = ?", (station_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"station {station_id} not found")
    return dict(row)


@app.post("/stations", response_model=Station, status_code=201, tags=["stations"], dependencies=[Auth])
def create_station(body: StationIn, conn: Conn):
    try:
        cur = conn.execute(
            "INSERT INTO stations (code, city, latitude, longitude) VALUES (?, ?, ?, ?)",
            (body.code, body.city, body.latitude, body.longitude),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(409, f"station code {body.code!r} already exists") from None
    return get_station(cur.lastrowid, conn)


# --- readings ----------------------------------------------------------------------

@app.get("/readings", response_model=Page, tags=["readings"])
def list_readings(
    conn: Conn,
    station_id: int | None = None,
    sensor: Sensor | None = None,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=C.MAX_LIMIT)] = C.DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
    order: Literal["asc", "desc"] = "asc",
):
    lo, hi = day_bounds(start, end)
    where = ["measured_at >= ?", "measured_at < ?"]
    args: list = [lo, hi]
    if station_id is not None:
        where.append("station_id = ?")
        args.append(station_id)
    if sensor is not None:
        where.append("sensor = ?")
        args.append(sensor)
    cond = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM readings WHERE {cond}", args).fetchone()[0]
    # 'order' is checked by Literal above, so only 'ASC'/'DESC' can reach the SQL text.
    rows = conn.execute(
        f"SELECT * FROM readings WHERE {cond} "
        f"ORDER BY measured_at {order.upper()}, reading_id LIMIT ? OFFSET ?",
        [*args, limit, offset],
    ).fetchall()
    nxt = offset + limit if offset + limit < total else None
    return {"total": total, "limit": limit, "offset": offset, "next_offset": nxt,
            "items": [dict(r) for r in rows]}


@app.get("/readings/{reading_id}", response_model=Reading, tags=["readings"])
def get_reading(reading_id: int, conn: Conn):
    row = conn.execute("SELECT * FROM readings WHERE reading_id = ?", (reading_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"reading {reading_id} not found")
    return dict(row)


def _station_exists(conn: sqlite3.Connection, station_id: int) -> None:
    if conn.execute("SELECT 1 FROM stations WHERE station_id = ?", (station_id,)).fetchone() is None:
        raise HTTPException(404, f"station {station_id} not found")


@app.post("/readings", response_model=Reading, status_code=201, tags=["readings"], dependencies=[Auth])
def create_reading(body: ReadingIn, conn: Conn):
    """Strict insert: the same (station, sensor, time) a second time is 409 Conflict."""
    _station_exists(conn, body.station_id)
    try:
        cur = conn.execute(
            "INSERT INTO readings (station_id, sensor, value, measured_at) VALUES (?, ?, ?, ?)",
            (body.station_id, body.sensor, body.value, body.iso_time()),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(409, "reading for this station, sensor and time already exists") from None
    return get_reading(cur.lastrowid, conn)


@app.put("/readings", response_model=Reading, tags=["readings"], dependencies=[Auth])
def upsert_reading(body: ReadingIn, conn: Conn, response: Response):
    """Idempotent upsert: sending the same body N times leaves exactly one row.
    201 when the row is new, 200 when it already existed (value is overwritten)."""
    _station_exists(conn, body.station_id)
    key = (body.station_id, body.sensor, body.iso_time())
    existed = conn.execute(
        "SELECT 1 FROM readings WHERE station_id = ? AND sensor = ? AND measured_at = ?", key
    ).fetchone()
    conn.execute(
        "INSERT INTO readings (station_id, sensor, value, measured_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (station_id, sensor, measured_at) DO UPDATE SET value = excluded.value",
        (body.station_id, body.sensor, body.value, body.iso_time()),
    )
    conn.commit()
    response.status_code = 200 if existed else 201
    row = conn.execute(
        "SELECT * FROM readings WHERE station_id = ? AND sensor = ? AND measured_at = ?", key
    ).fetchone()
    return dict(row)


@app.patch("/readings/{reading_id}", response_model=Reading, tags=["readings"], dependencies=[Auth])
def update_reading(reading_id: int, body: ReadingUpdate, conn: Conn):
    current = get_reading(reading_id, conn)
    try:   # same range check as for a new reading
        ReadingIn(station_id=current["station_id"], sensor=current["sensor"],
                  value=body.value, measured_at=current["measured_at"])
    except ValidationError as e:
        raise HTTPException(422, e.errors()[0]["msg"]) from None
    conn.execute("UPDATE readings SET value = ? WHERE reading_id = ?", (body.value, reading_id))
    conn.commit()
    return get_reading(reading_id, conn)


@app.delete("/readings/{reading_id}", status_code=204, tags=["readings"], dependencies=[Auth])
def delete_reading(reading_id: int, conn: Conn):
    cur = conn.execute("DELETE FROM readings WHERE reading_id = ?", (reading_id,))
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, f"reading {reading_id} not found")
    return Response(status_code=204)


# --- analytics (SQL does the work) ------------------------------------------------

@app.get("/stats/daily", response_model=list[DailyStat], tags=["stats"])
def daily_stats(
    conn: Conn,
    sensor: Sensor = "pm25",
    station_id: int | None = None,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
):
    """Per station and day: count, average, min, max; for pm25 also hours above the limit."""
    lo, hi = day_bounds(start, end)
    sql = """
        SELECT r.station_id, s.city, r.sensor,
               substr(r.measured_at, 1, 10)            AS day,
               COUNT(*)                                AS n,
               ROUND(AVG(r.value), 2)                  AS avg,
               MIN(r.value)                            AS min,
               MAX(r.value)                            AS max,
               SUM(CASE WHEN r.value > ? THEN 1 ELSE 0 END) AS hours_over_limit
        FROM readings r
        JOIN stations s USING (station_id)
        WHERE r.sensor = ? AND r.measured_at >= ? AND r.measured_at < ?
          AND (? IS NULL OR r.station_id = ?)
        GROUP BY r.station_id, s.city, r.sensor, day
        ORDER BY day, r.station_id
    """
    rows = conn.execute(sql, (C.PM25_LIMIT, sensor, lo, hi, station_id, station_id)).fetchall()
    out = [dict(r) for r in rows]
    if sensor != "pm25":
        for r in out:
            r["hours_over_limit"] = None
    return out


@app.get("/stats/ranking", tags=["stats"])
def ranking(
    conn: Conn,
    sensor: Sensor = "pm25",
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
):
    """Cities ranked by the average value (window function RANK)."""
    lo, hi = day_bounds(start, end)
    sql = """
        WITH city_avg AS (
            SELECT s.city, ROUND(AVG(r.value), 2) AS avg, COUNT(*) AS n
            FROM readings r JOIN stations s USING (station_id)
            WHERE r.sensor = ? AND r.measured_at >= ? AND r.measured_at < ?
            GROUP BY s.city
        )
        SELECT RANK() OVER (ORDER BY avg DESC) AS rank, city, avg, n
        FROM city_avg
        ORDER BY rank, city
    """
    return [dict(r) for r in conn.execute(sql, (sensor, lo, hi))]
