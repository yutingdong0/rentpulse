import sqlite3

from rentpulse.monitoring import GAP_SECONDS, check_gaps, initialize_monitoring, record
from rentpulse.status import render_collection


def test_collection_outage_and_recovery_are_site_specific_and_persistent(tmp_path):
    path = tmp_path / "activity.sqlite3"
    start = 1_800_000_000
    with sqlite3.connect(path) as db:
        initialize_monitoring(db)
        record(db, start, "south", "plans", "成功")
        record(db, start, "diemen", "plans", "成功")
        record(db, start + 300, "south", "plans", "冷却", "15 分钟后重试")
        record(db, start + 590, "diemen", "plans", "成功")
        record(db, start + 590, "south", "units", "成功")
        check_gaps(db, start + GAP_SECONDS - 1, start)
        assert not db.execute(
            "SELECT id FROM collection_activity WHERE pending"
        ).fetchall()
        check_gaps(db, start + GAP_SECONDS, start)
        outage = db.execute(
            "SELECT site, outcome, detail FROM collection_activity WHERE pending"
        ).fetchone()
        assert outage[:2] == ("south", "中断")
        assert "15 分钟后重试" in outage[2]

    with sqlite3.connect(path) as db:
        check_gaps(db, start + 610, start + 605)
        record(db, start + 620, "south", "plans", "成功")
        check_gaps(db, start + 620, start + 605)
        check_gaps(db, start + 630, start + 605)
        assert db.execute(
            "SELECT site, outcome FROM collection_activity WHERE pending ORDER BY id"
        ).fetchall() == [("south", "中断"), ("south", "恢复")]


def test_collection_history_escapes_details_and_keeps_navigation():
    html = render_collection(
        [(1_800_000_000, "south", "plans", "中断", "<invalid>", 1)], "south", 2
    )
    assert '<a href="/collection" aria-current="page">采集历史</a>' in html
    assert '<a href="/history">历史</a>' in html
    assert "/collection?site=south&amp;page=1" in html
    assert "South East" in html
    assert "&lt;invalid&gt;" in html
    assert "通知待发送" in html
