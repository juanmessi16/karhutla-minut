
"""Penyimpanan laporan (SQLite)."""

import json
import sqlite3
from datetime import datetime, timedelta

from config import Config
from .geo import haversine_m


SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    lat REAL, lon REAL,
    reporter_name TEXT, phone TEXT, description TEXT, image_path TEXT,
    nearest_place TEXT, nearest_place_m REAL, kecamatan TEXT,
    validation_status TEXT, validation_reason TEXT,
    llm_source TEXT, llm_json TEXT,
    is_fire INTEGER, severity TEXT, confidence REAL,
    final_status TEXT, xai_text TEXT, recommendation TEXT, flags TEXT,
    notified INTEGER DEFAULT 0, notify_info TEXT,
    handled INTEGER DEFAULT 0
);
"""


def conn():
    """Membuat koneksi ke database SQLite."""
    c = sqlite3.connect(Config.DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    """Membuat database dan tabel jika belum tersedia."""
    Config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with conn() as c:
        c.executescript(SCHEMA)


def insert_report(data: dict) -> int:
    """Menyimpan laporan baru ke database."""
    cols = list(data.keys())

    sql = (
        f"INSERT INTO reports ({','.join(cols)}) "
        f"VALUES ({','.join('?' * len(cols))})"
    )

    with conn() as c:
        cur = c.execute(sql, [data[k] for k in cols])
        return cur.lastrowid


def update_report(rid: int, **fields):
    """Memperbarui data laporan berdasarkan ID."""
    if not fields:
        return

    sets = ", ".join(f"{k}=?" for k in fields)

    with conn() as c:
        c.execute(
            f"UPDATE reports SET {sets} WHERE id=?",
            [*fields.values(), rid]
        )


def get_report(rid: int):
    """Mengambil satu laporan berdasarkan ID."""
    with conn() as c:
        r = c.execute(
            "SELECT * FROM reports WHERE id=?",
            (rid,)
        ).fetchone()

    return _row(r) if r else None


def delete_report(rid: int) -> bool:
    """
    Menghapus satu laporan berdasarkan ID.

    Mengembalikan:
        True  : Jika laporan berhasil dihapus.
        False : Jika laporan tidak ditemukan.
    """
    with conn() as c:
        cur = c.execute(
            "DELETE FROM reports WHERE id=?",
            (rid,)
        )

        deleted = cur.rowcount > 0

    return deleted


def list_reports(limit: int = 200):
    """Mengambil daftar laporan terbaru."""
    with conn() as c:
        rows = c.execute(
            "SELECT * FROM reports ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()

    return [_row(r) for r in rows]


def count_by_status():
    """Menghitung jumlah laporan berdasarkan status."""
    with conn() as c:
        rows = c.execute(
            """
            SELECT final_status, COUNT(*) n
            FROM reports
            GROUP BY final_status
            """
        ).fetchall()

    return {r["final_status"]: r["n"] for r in rows}


def nearby_recent(lat, lon, radius_m, window_min, exclude_id=None):
    """
    Mencari laporan valid lain di sekitar titik
    dalam jendela waktu tertentu.
    """
    since = (
        datetime.now() - timedelta(minutes=window_min)
    ).isoformat(timespec="seconds")

    with conn() as c:
        rows = c.execute(
            """
            SELECT id, lat, lon
            FROM reports
            WHERE created_at >= ?
            AND lat IS NOT NULL
            AND validation_status = 'VALID'
            """,
            (since,)
        ).fetchall()

    return [
        r["id"]
        for r in rows
        if r["id"] != exclude_id
        and haversine_m(lat, lon, r["lat"], r["lon"]) <= radius_m
    ]


def fetch_latest_reports(limit: int = 200):
    """Alias for list_reports – used by dashboard blueprint and report module."""
    return list_reports(limit)


def _row(r):
    """Mengubah SQLite Row menjadi dictionary."""
    d = dict(r)

    for k in ("llm_json", "flags"):
        try:
            d[k] = json.loads(d[k]) if d.get(k) else {}
        except (TypeError, ValueError):
            d[k] = {}

    return d
