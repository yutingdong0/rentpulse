"""Persist collection activity and detect gaps in recurring plan-list reports."""

from datetime import datetime
from zoneinfo import ZoneInfo

SITES = {"south": "South East", "diemen": "Diemen"}
GAP_SECONDS = 10 * 60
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


def check_gaps(db, now, started):
    for site, label in SITES.items():
        last_ok = db.execute(
            """SELECT max(checked) FROM collection_activity
               WHERE site=? AND scope='plans' AND outcome='成功'""",
            (site,),
        ).fetchone()[0]
        transition = db.execute(
            """SELECT outcome FROM collection_activity
               WHERE site=? AND scope='plans' AND outcome IN ('中断', '恢复')
               ORDER BY id DESC LIMIT 1""",
            (site,),
        ).fetchone()
        was_down = transition == ("中断",)
        down = now - (started if last_ok is None else last_ok) >= GAP_SECONDS
        if down == was_down:
            continue
        if down:
            last = "本次服务尚无成功采集" if last_ok is None else local_time(last_ok)
            problem = db.execute(
                """SELECT outcome, detail FROM collection_activity
                   WHERE site=? AND scope='plans' AND checked>=?
                     AND outcome IN ('失败', '冷却', '关闭')
                   ORDER BY id DESC LIMIT 1""",
                (site, started if last_ok is None else last_ok),
            ).fetchone()
            reason = "未收到新的有效房型列表"
            if problem:
                reason = " · ".join(filter(None, problem))
            detail = (
                f"{label} 连续 10 分钟未收到有效房型列表\n最近成功：{last}\n{reason}"
            )
            record(db, now, site, "plans", "中断", detail, pending=True)
        else:
            detail = f"{label} 房型列表已恢复上报 · {local_time(last_ok)}"
            record(db, now, site, "plans", "恢复", detail, pending=True)
    with db:
        db.execute(
            """DELETE FROM collection_activity WHERE checked<? AND pending=0
               AND id NOT IN (
                   SELECT max(id) FROM collection_activity
                   WHERE scope='plans' AND outcome IN ('成功', '中断', '恢复')
                   GROUP BY site, outcome
               )""",
            (now - RETENTION_SECONDS,),
        )
