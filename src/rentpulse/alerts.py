"""Local delivery and persistent deduplication for browser observations."""

import json
import re
import sqlite3
import subprocess
import sys
from time import time
from urllib.parse import urlencode

from .ourdomain import (
    Plan,
    PlanAction,
    parse_diemen_table,
    parse_south_panel,
    parse_units,
)
from .telegram import api, credentials

SITES = {
    "south": (
        "187334",
        "South East",
        "https://ourdomain-amsterdam-south-east-rentcafewebsiteuk.securerc.co.uk/onlineleasing/shell-ourdomain-amsterdam-south-east/",
    ),
    "diemen": (
        "184283",
        "Diemen",
        "https://thisisourdomain.securerc.co.uk/onlineleasing/ourdomain-amsterdam-diemen2/",
    ),
}


def results_url(site, plan):
    property_id, _, base = SITES[site]
    query = urlencode({"myOlePropertyId": property_id, "floorPlans": plan})
    return f"{base}availableunits.aspx?{query}"


def notification_account():
    account = credentials()
    if sys.platform == "win32" and account is None:
        raise RuntimeError("Windows 需要先运行 python -m rentpulse --connect-telegram")
    return account


def notify(message: str) -> None:
    if account := notification_account():
        token, chat = account
        api(
            token,
            "sendMessage",
            chat_id=chat,
            text=message,
            disable_web_page_preview="true",
        )
    else:
        script = 'on run argv\n display notification (item 1 of argv) with title "RentPulse" sound name "Glass"\nend run'
        subprocess.run(
            ["/usr/bin/osascript", "-e", script, message], check=True, timeout=10
        )


def initialize(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS alerts (
        site TEXT, plan TEXT, item TEXT, active INTEGER, changed TEXT,
        PRIMARY KEY(site, plan, item))""")
    db.execute("""CREATE TABLE IF NOT EXISTS observations (
        site TEXT, plan TEXT, kind TEXT, name TEXT, state TEXT,
        seen INTEGER, unseen INTEGER, checked TEXT,
        PRIMARY KEY(site, plan, kind))""")
    db.execute("""CREATE TABLE IF NOT EXISTS unit_presence (
        site TEXT, plan TEXT, item TEXT, first_missing INTEGER, qualified INTEGER NOT NULL,
        PRIMARY KEY(site, plan, item))""")
    db.execute("""CREATE TABLE IF NOT EXISTS listing_snapshot (
        site TEXT, plan TEXT, item TEXT, number TEXT, furnishing TEXT, rent TEXT,
        PRIMARY KEY(site, plan, item))""")

    db.execute("""CREATE TABLE IF NOT EXISTS plan_targets (
        site TEXT, plan TEXT, name TEXT, beds INTEGER,
        PRIMARY KEY(site, plan))""")
    db.execute("""CREATE TABLE IF NOT EXISTS history_state (
        site TEXT, plan TEXT, kind TEXT, value TEXT, checked TEXT,
        PRIMARY KEY(site, plan, kind))""")
    db.execute("""CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY, site TEXT, name TEXT, detail TEXT,
        previous_check TEXT, checked TEXT DEFAULT CURRENT_TIMESTAMP)""")


def _track(db, site, plan, kind, value, name, changes):
    previous = db.execute(
        "SELECT value, checked FROM history_state WHERE site=? AND plan=? AND kind=?",
        (site, plan, kind),
    ).fetchone()
    old, checked = previous if previous else (None, None)
    if old != value:
        db.executemany(
            "INSERT INTO history(site, name, detail, previous_check) VALUES (?,?,?,?)",
            ((site, name, detail, checked) for detail in changes(old)),
        )
    db.execute(
        "INSERT OR REPLACE INTO history_state VALUES (?,?,?,?,CURRENT_TIMESTAMP)",
        (site, plan, kind, value),
    )


def _unit_changes(old, current):
    previous = json.loads(old) if old else {}
    for item in sorted(current.keys() - previous.keys()):
        yield f"看到房源 #{current[item]}"
    for item in sorted(previous.keys() - current.keys()):
        yield f"本次结果未看到 #{previous[item]}"


def _record_absences(db, site, plan, seen):
    """Track gaps between comparable reads without declaring a withdrawal."""
    now = int(time())
    for item, first_missing, qualified in db.execute(
        "SELECT item, first_missing, qualified FROM unit_presence WHERE site=? AND plan=?",
        (site, plan),
    ).fetchall():
        if item in seen or qualified:
            continue
        if first_missing is None or now - first_missing > 900:
            db.execute(
                "UPDATE unit_presence SET first_missing=? WHERE site=? AND plan=? AND item=?",
                (now, site, plan, item),
            )
        elif now - first_missing >= 90:
            db.execute(
                "UPDATE unit_presence SET qualified=1 WHERE site=? AND plan=? AND item=?",
                (site, plan, item),
            )


def observe(db, event, send=notify):
    """Process a single scoped fragment. Each successful delivery commits separately."""
    site = event["site"]
    prop, location, base = SITES[site]
    html = event.get("html")
    if event["kind"] in {"plans", "units"} and not isinstance(html, str):
        raise TypeError("Invalid fragment")
    link = base + "floorplans.aspx"
    messages = []
    closed = []
    observations = []
    listings = None
    comparable = False
    plan_states = []
    targets = []
    reset_checks = []
    verified = None
    verification = None
    if event["kind"] == "units":
        plan = event["plan"]
        beds = event["beds"]
        if not isinstance(plan, str) or not plan.isdecimal() or type(beds) is not int:
            raise ValueError("Invalid plan")
        if event["property"] != prop:
            raise ValueError("Invalid property")
        url = results_url(site, plan)
        units = parse_units(html, url, Plan(prop, plan, beds))
        comparable = event.get("comparable") is True
        listings = {unit.unit_id: unit for unit in units}
        name = units[0].plan_name
        if event.get("automatic") is True:
            expected = db.execute(
                "SELECT name, beds FROM plan_targets WHERE site=? AND plan=?",
                (site, plan),
            ).fetchone()
            if expected != (name, beds):
                raise ValueError("Result does not match the observed plan")
            verified = plan
        known = {
            row[0]
            for row in db.execute(
                """SELECT item FROM alerts WHERE site=? AND plan=? AND active=1
                   AND item NOT IN ('check','verification')""",
                (site, plan),
            )
        }
        seen = set(listings)
        observations.append(
            (site, plan, "units", name, "listed", len(seen), len(known - seen))
        )
        link = url
        for unit in units:
            rent = f" · €{unit.base_rent_eur}" if unit.base_rent_eur is not None else ""
            messages.append(
                (plan, unit.unit_id, f"{unit.plan_name} · #{unit.number}{rent}")
            )
    elif event["kind"] == "plans":
        plans = (
            [parse_south_panel(html)] if site == "south" else parse_diemen_table(html)
        )
        for listing in plans:
            key = listing.plan_id if site == "south" else listing.name.casefold()
            observations.append(
                (site, key, "plans", listing.name, listing.action.value, None, None)
            )
            plan_states.append((key, listing))
            if listing.action == PlanAction.CHECK:
                if listing.plan_id:
                    targets.append(
                        (site, listing.plan_id, listing.name, listing.bedrooms)
                    )
                suffix = "正在核对房号" if listing.plan_id else "结果页无法核实"
                messages.append(
                    (key, "check", f"{listing.name} · 官网开放查询（{suffix}）")
                )
            else:
                reset_checks.append(key)
                if listing.action == PlanAction.FULL:
                    closed.append(key)
    elif event["kind"] == "verification":
        plan = event["plan"]
        failure = event["failure"]
        if not isinstance(failure, str) or (
            failure
            not in {
                "结果页无法核实",
                "遇到访问限制，暂停核查",
                "结果页加载失败（网络或超时）",
                "结果页加载失败（跳转）",
                "结果页解析失败（缺少可识别的房型标题或房源表）",
                "结果页解析失败（页面结构异常）",
                "接收端连接失败",
            }
            and not re.fullmatch(
                r"(?:结果页加载失败|接收端拒绝)（HTTP [1-5][0-9]{2}）", failure
            )
        ):
            raise ValueError("Unknown verification outcome")
        target = db.execute(
            "SELECT name FROM plan_targets WHERE site=? AND plan=?", (site, plan)
        ).fetchone()
        if not target:
            raise ValueError("Unknown verification target")
        verification = plan, target[0], failure
        messages.append((plan, "verification", f"{target[0]} · {failure}"))
        link = results_url(site, plan)
    else:
        raise ValueError("Unknown observation")
    with db:
        db.executemany("INSERT OR REPLACE INTO plan_targets VALUES (?,?,?,?)", targets)
        for key, listing in plan_states:
            labels = {
                PlanAction.CHECK: "官网开放查询",
                PlanAction.REGISTER: "官网显示可登记通知",
                PlanAction.FULL: "官网显示已订满",
            }
            _track(
                db,
                site,
                key,
                "plans",
                listing.action,
                listing.name,
                lambda _, label=labels[listing.action]: [label],
            )
            if listing.action != PlanAction.CHECK:
                db.execute(
                    "UPDATE alerts SET active=0 WHERE site=? AND item='verification' AND plan IN "
                    "(SELECT plan FROM plan_targets WHERE site=? AND name=?)",
                    (site, site, listing.name),
                )
                db.execute(
                    """DELETE FROM history_state WHERE site=? AND kind='verification'
                       AND plan IN (SELECT plan FROM plan_targets WHERE site=? AND name=?)""",
                    (site, site, listing.name),
                )
                db.execute(
                    "DELETE FROM plan_targets WHERE site=? AND name=?",
                    (site, listing.name),
                )
        for key in reset_checks:
            db.execute(
                "UPDATE alerts SET active=0 WHERE site=? AND plan=? AND item='check'",
                (site, key),
            )
        if verification:
            failed_plan, name, failure = verification
            _track(
                db,
                site,
                failed_plan,
                "verification",
                failure,
                name,
                lambda _: [failure],
            )
        if verified:
            db.execute(
                "UPDATE alerts SET active=0 WHERE site=? AND plan=? AND item='verification'",
                (site, verified),
            )
            db.execute(
                "DELETE FROM history_state WHERE site=? AND plan=? AND kind='verification'",
                (site, verified),
            )
        if comparable:
            current = {item: unit.number for item, unit in listings.items()}
            _track(
                db,
                site,
                plan,
                "units",
                json.dumps(current, sort_keys=True),
                units[0].plan_name,
                lambda old: _unit_changes(old, current),
            )
        if comparable:
            _record_absences(db, site, plan, seen)
        db.executemany(
            """INSERT OR REPLACE INTO observations
               VALUES (?,?,?,?,?,?,?,CURRENT_TIMESTAMP)""",
            observations,
        )
        if listings is not None:
            recent_rents = {}
            if event.get("automatic") is not True:
                recent_rents = {
                    (item, number): rent
                    for item, number, rent in db.execute(
                        "SELECT item, number, rent FROM listing_snapshot WHERE site=? AND plan=?",
                        (site, plan),
                    )
                }
            db.execute(
                "DELETE FROM listing_snapshot WHERE site=? AND plan=?", (site, plan)
            )
            db.executemany(
                "INSERT INTO listing_snapshot VALUES (?,?,?,?,?,?)",
                (
                    (
                        site,
                        plan,
                        unit.unit_id,
                        unit.number,
                        unit.furnishing,
                        str(unit.base_rent_eur)
                        if unit.base_rent_eur is not None
                        else recent_rents.get((unit.unit_id, unit.number)),
                    )
                    for unit in listings.values()
                ),
            )
        for key in closed:
            db.execute(
                "DELETE FROM history_state WHERE site=? AND plan=? AND kind='units'",
                (site, key),
            )
            db.execute(
                "DELETE FROM listing_snapshot WHERE site=? AND plan=?", (site, key)
            )
            db.execute("DELETE FROM unit_presence WHERE site=? AND plan=?", (site, key))
            db.execute(
                "UPDATE alerts SET active=0, changed=CURRENT_TIMESTAMP WHERE site=? AND plan=? AND active=1",
                (site, key),
            )
    count = 0
    for plan, item, detail in messages:
        key = (site, plan, item)
        if item in {"check", "verification"}:
            already_active = db.execute(
                "SELECT 1 FROM alerts WHERE site=? AND plan=? AND item=? AND active=1",
                key,
            ).fetchone()
        else:
            already_active = db.execute(
                "SELECT 1 FROM alerts WHERE site=? AND item=? AND active=1 LIMIT 1",
                (site, item),
            ).fetchone()
        seen_again = (
            item not in {"check", "verification"}
            and comparable
            and already_active
            and db.execute(
                "SELECT 1 FROM unit_presence WHERE site=? AND plan=? AND item=? AND qualified=1",
                key,
            ).fetchone()
        )
        if seen_again:
            detail = f"再次看到 · {detail}（此前连续未出现在结果中）"
        if not already_active or seen_again:
            send(f"OurDomain {location} · {detail}\n{link}")
            count += 1
        with db:
            if item not in {"check", "verification"}:
                # Only the last observed plan can close this unit. Fold any
                # previous plan-scoped records into the current one.
                db.execute(
                    "DELETE FROM alerts WHERE site=? AND item=? AND plan<>?",
                    (site, item, plan),
                )
                db.execute(
                    "DELETE FROM unit_presence WHERE site=? AND item=?",
                    (site, item),
                )
                if comparable:
                    db.execute(
                        "INSERT INTO unit_presence VALUES (?,?,?,NULL,0)",
                        key,
                    )
            db.execute(
                """INSERT INTO alerts VALUES (?,?,?,1,CURRENT_TIMESTAMP)
                   ON CONFLICT(site,plan,item) DO UPDATE
                   SET active=1, changed=CURRENT_TIMESTAMP WHERE alerts.active=0""",
                key,
            )
    return count
