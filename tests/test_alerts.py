import sqlite3
from pathlib import Path

import pytest

from rentpulse.alerts import initialize, observe

fixtures = Path(__file__).parent / "fixtures"
event = {
    "kind": "units",
    "site": "south",
    "plan": "20",
    "property": "187334",
    "beds": 1,
    "html": (fixtures / "south.html").read_text(encoding="utf-8"),
}
full = {
    "kind": "plans",
    "site": "south",
    "html": """<section id="FP_Detail_20"><h2>1 Bed Superior</h2><table>
<tr><td>Bed</td><td>1</td></tr><tr><td><button>Fully booked</button></td></tr>
</table></section>""",
}


def test_persistent_alerts_and_reopening(tmp_path):
    log = []
    path = tmp_path / "test.db"
    db = sqlite3.connect(path)
    initialize(db)
    assert observe(db, event, log.append) == 2
    db.close()
    db = sqlite3.connect(path)
    with pytest.raises(ValueError):
        observe(db, dict(event, html="<h1>Login</h1>"), log.append)
    assert observe(db, event, log.append) == 0
    assert observe(db, full, log.append) == 0
    assert observe(db, event, log.append) == 2
    assert "#A" in log[0] and "availableunits.aspx" in log[0]
    db.close()


def test_retry_partial_delivery_and_include_studios():
    db = sqlite3.connect(":memory:")
    initialize(db)
    log = []

    def flaky(message):
        if log:
            raise OSError
        log.append(message)

    with pytest.raises(OSError):
        observe(db, event, flaky)
    assert observe(db, event, log.append) == 1
    studio = dict(
        event,
        site="diemen",
        property="184283",
        plan="40",
        beds=0,
        html=(fixtures / "diemen.html").read_text(encoding="utf-8"),
    )
    assert observe(db, studio, log.append) == 1
    assert observe(db, studio, log.append) == 0
    assert "floorPlans=40" in log[-1]
    db.close()


def test_existing_unit_keeps_identity_after_plan_change(tmp_path):
    log = []
    with sqlite3.connect(tmp_path / "test.db") as db:
        initialize(db)
        db.execute("INSERT INTO alerts VALUES ('south','20','31',1,CURRENT_TIMESTAMP)")
        moved = dict(
            event, plan="21", html=event["html"].replace("divFPH_20", "divFPH_21")
        )
        assert observe(db, moved, log.append) == 1
        assert "#B" in log[0]
        assert observe(db, full, log.append) == 0
        assert observe(db, moved, log.append) == 0
        new_full = dict(full, html=full["html"].replace("FP_Detail_20", "FP_Detail_21"))
        assert observe(db, new_full, log.append) == 0
        assert observe(db, moved, log.append) == 2
        assert db.execute("SELECT DISTINCT plan FROM alerts").fetchall() == [("21",)]


def test_missing_unit_is_recorded_without_resetting_its_alert(tmp_path):
    log = []
    with sqlite3.connect(tmp_path / "test.db") as db:
        initialize(db)
        assert observe(db, event, log.append) == 2


def test_reappearance_requires_two_spaced_comparable_misses(tmp_path, monkeypatch):
    log = []
    now = 1000
    monkeypatch.setattr("rentpulse.alerts.time", lambda: now)
    sample = dict(event, comparable=True)
    one_row = dict(
        sample, html=sample["html"].split('<tr id="unitrow_32"')[0] + "</table>"
    )
    path = tmp_path / "test.db"
    with sqlite3.connect(path) as db:
        initialize(db)
        assert observe(db, sample, log.append) == 2
        assert observe(db, one_row, log.append) == 0
        now += 10
        assert observe(db, one_row, log.append) == 0
        now += 100
        assert observe(db, dict(one_row, comparable=False), log.append) == 0
        with pytest.raises(ValueError):
            observe(db, dict(sample, html="<h1>Access denied</h1>"), log.append)
        assert observe(db, sample, log.append) == 0
        assert observe(db, one_row, log.append) == 0
        now += 120
        assert observe(db, one_row, log.append) == 0
    with sqlite3.connect(path) as db:

        def fail(_):
            raise OSError("Temporary delivery failure")

        with pytest.raises(OSError):
            observe(db, sample, fail)
        assert observe(db, sample, log.append) == 1
        assert "再次看到" in log[-1] and "#B" in log[-1]
        assert observe(db, sample, log.append) == 0
        one_row = dict(
            event, html=event["html"].split('<tr id="unitrow_32"')[0] + "</table>"
        )
        assert observe(db, one_row, log.append) == 0
        query = "SELECT seen, unseen FROM observations WHERE kind='units'"
        assert db.execute(query).fetchone() == (1, 1)
        with pytest.raises(ValueError):
            observe(db, dict(event, html="<h1>Access denied</h1>"), log.append)
        assert db.execute(query).fetchone() == (1, 1)
        assert observe(db, event, log.append) == 0
        assert db.execute(query).fetchone() == (2, 0)
        assert observe(db, full, log.append) == 0
        assert observe(db, event, log.append) == 2


def test_automatic_check_and_history_keep_inventory_evidence_separate():
    log = []
    studio = dict(
        event,
        site="diemen",
        property="184283",
        plan="40",
        beds=0,
        comparable=True,
        automatic=True,
        html=(fixtures / "diemen.html").read_text(encoding="utf-8"),
    )
    plan = {
        "site": "diemen",
        "kind": "plans",
        "html": """<table>
<tr><th>Floor Plan</th><th>Bed</th><th>Availability</th></tr>
<tr><td>Superior Plus Studio | Furnished</td><td>Studio</td>
<td><button data-result-plan="40">Check Availability 1</button></td></tr></table>""",
    }
    failed = {
        "site": "diemen",
        "kind": "verification",
        "plan": "40",
        "failure": "结果页无法核实",
    }

    with sqlite3.connect(":memory:") as db:
        initialize(db)
        assert observe(db, plan, log.append) == 1
        assert "正在核对房号" in log[-1]
        assert observe(db, failed, log.append) == 1
        assert observe(db, failed, log.append) == 0
        assert observe(db, studio, log.append) == 1
        assert "#D" in log[-1]
        assert observe(db, failed, log.append) == 1
        assert db.execute("SELECT number FROM listing_snapshot").fetchall() == [("D",)]
        register = dict(
            plan, html=plan["html"].replace("Check Availability 1", "Get Notified")
        )
        assert observe(db, register, log.append) == 0
        assert observe(db, plan, log.append) == 1
        assert db.execute("SELECT detail FROM history ORDER BY id").fetchall() == [
            ("官网开放查询",),
            ("结果页无法核实",),
            ("看到房源 #D",),
            ("结果页无法核实",),
            ("官网显示可登记通知",),
            ("官网开放查询",),
        ]


def test_history_only_records_a_missing_unit_on_comparable_results():
    with sqlite3.connect(":memory:") as db:
        initialize(db)
        observe(db, dict(event, comparable=True), lambda _: None)
        one_row = event["html"].split('<tr id="unitrow_32"')[0] + "</table>"
        observe(db, dict(event, html=one_row), lambda _: None)
        assert db.execute("SELECT COUNT(*) FROM history").fetchone() == (2,)
        observe(db, dict(event, html=one_row, comparable=True), lambda _: None)
        assert db.execute(
            "SELECT detail, previous_check IS NOT NULL FROM history ORDER BY id DESC LIMIT 1"
        ).fetchone() == ("本次结果未看到 #B", 1)


@pytest.mark.parametrize(
    "reason",
    [
        "结果页加载失败（HTTP 502）",
        "结果页解析失败（缺少可识别的房型标题或房源表）",
        "接收端拒绝（HTTP 422）",
    ],
)
def test_verification_history_records_the_stage(reason):
    messages = []
    check = {
        **full,
        "html": full["html"].replace("Fully booked", "Check availability"),
    }
    with sqlite3.connect(":memory:") as db:
        initialize(db)
        observe(db, check, messages.append)
        observe(
            db,
            {"site": "south", "kind": "verification", "plan": "20", "failure": reason},
            messages.append,
        )
        assert reason in messages[-1]
        assert db.execute(
            "SELECT detail FROM history ORDER BY id DESC LIMIT 1"
        ).fetchone() == (reason,)


def test_later_missing_rent_does_not_replace_a_verified_rent():
    with sqlite3.connect(":memory:") as db:
        initialize(db)

        def read(sample):
            observe(db, sample, lambda _: None)

        read(event)
        missing = dict(event, html=event["html"].replace("€ 2.150", "—"))
        read(missing)
        assert db.execute(
            "SELECT rent FROM listing_snapshot WHERE number='A'"
        ).fetchone() == ("2150",)
        changed = dict(event, html=event["html"].replace("€ 2.150", "€ 2.200"))
        read(changed)
        assert db.execute(
            "SELECT rent FROM listing_snapshot WHERE number='A'"
        ).fetchone() == ("2200",)


def test_automatic_check_with_missing_rent_shows_unknown():
    with sqlite3.connect(":memory:") as db:
        initialize(db)
        check = dict(
            full, html=full["html"].replace("Fully booked", "Check availability")
        )
        observe(db, check, lambda _: None)
        observe(db, event, lambda _: None)
        missing = dict(
            event, automatic=True, html=event["html"].replace("€ 2.150", "—")
        )
        observe(db, missing, lambda _: None)
        assert db.execute(
            "SELECT rent FROM listing_snapshot WHERE number='A'"
        ).fetchone() == (None,)
