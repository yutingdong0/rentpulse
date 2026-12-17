"""Persist collection activity for the local receiver."""

from datetime import datetime
from zoneinfo import ZoneInfo

SITES = {"south": "South East", "diemen": "Diemen"}
RETENTION_SECONDS = 7 * 86400
AMSTERDAM = ZoneInfo("Europe/Amsterdam")


def initialize_monitoring(db):
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS collection_activity (
            id INTEGER PRIMARY KEY,
            checked REAL NOT NULL,
            site TEXT NOT NULL,
            scope TEXT NOT NULL,
            outcome TEXT NOT NULL,
            detail TEXT NOT NULL,
            pending INTEGER NOT NULL
        )""")
        db.execute("""CREATE INDEX IF NOT EXISTS collection_scope
            ON collection_activity(site, scope, outcome, checked)""")


def record(db, now, site, scope, outcome, detail="", pending=False):
    with db:
        db.execute(
            """INSERT INTO collection_activity
               (checked, site, scope, outcome, detail, pending)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (now, site, scope, outcome, detail, pending),
        )


def local_time(timestamp):
    return datetime.fromtimestamp(timestamp, AMSTERDAM).strftime("%Y-%m-%d %H:%M:%S %Z")
