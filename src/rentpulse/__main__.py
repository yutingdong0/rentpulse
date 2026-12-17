"""Receive local browser observations. Never contact rental portals."""

import json
import re
import sqlite3
import sys
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from subprocess import SubprocessError
from threading import Event, Lock, Thread
from time import monotonic, time
from urllib.parse import parse_qs

from .alerts import initialize, notification_account, notify, observe
from .monitoring import (
    RETENTION_SECONDS,
    SITES,
    check_gaps,
    initialize_monitoring,
    local_time,
    record,
)
from .status import PAGE_SIZE, render_collection, render_history, render_status
from .telegram import setup

STALE_AFTER_SECONDS = 6 * 60


class Receiver(ThreadingHTTPServer):
    # Finish deliveries before closing SQLite on shutdown.
    daemon_threads = False

    def __init__(self, address, path):
        super().__init__(address, Handler)
        self.delivery_lock = Lock()
        self.latest = {}
        self.tabs = {}
        self.closed_scopes = set()
        self.db = sqlite3.connect(path, check_same_thread=False)
        initialize(self.db)
        initialize_monitoring(self.db)
        self.started = time()
        self.update_inventory()

    def check_collection(self, send=notify):
        with self.delivery_lock:
            check_gaps(self.db, time(), self.started)
            pending = self.db.execute(
                """SELECT id, detail FROM collection_activity
                   WHERE pending=1 ORDER BY id"""
            ).fetchall()
        for event_id, detail in pending:
            send(f"RentPulse · 采集状态\n{detail}")
            with self.delivery_lock, self.db:
                self.db.execute(
                    "UPDATE collection_activity SET pending=0 WHERE id=?", (event_id,)
                )

    def watch_collection(self, stop):
        while not stop.wait(30):
            try:
                self.check_collection()
            except (RuntimeError, OSError, sqlite3.Error, SubprocessError):
                print(
                    "RentPulse: collection watchdog check or delivery failed",
                    flush=True,
                )

    def collection_history(self, site, page):
        where = "AND site=?" if site else ""
        params = (site,) if site else ()
        with self.delivery_lock:
            return self.db.execute(
                f"""SELECT checked, site, scope, outcome, detail, pending
                   FROM collection_activity WHERE checked >= ? {where}
                   ORDER BY id DESC LIMIT ? OFFSET ?""",
                (
                    time() - RETENTION_SECONDS,
                    *params,
                    PAGE_SIZE + 1,
                    (page - 1) * PAGE_SIZE,
                ),
            ).fetchall()

    def update_inventory(self):
        rows = self.db.execute(
            """SELECT site, name, kind, state, seen, unseen, checked, plan
               FROM observations ORDER BY site, plan, kind"""
        )
        self.inventory = tuple(rows)
        self.listings = tuple(
            self.db.execute(
                """SELECT l.site, l.plan, o.name, l.number, l.furnishing, l.rent, o.checked
                   FROM listing_snapshot l JOIN observations o
                   ON l.site=o.site AND l.plan=o.plan AND o.kind='units'
                   ORDER BY l.site, o.name, l.number"""
            )
        )

    def history_page(self, site, page, size):
        where = "WHERE site=?" if site else ""
        params = (site,) if site else ()
        with self.delivery_lock:
            return self.db.execute(
                f"""SELECT site, name, detail, checked, previous_check FROM history
                    {where} ORDER BY id DESC LIMIT ? OFFSET ?""",
                (*params, size + 1, (page - 1) * size),
            ).fetchall()

    def status_context(self):
        now = monotonic()
        cooling = {}
        for (site, kind, _), _, retry in self.tabs.values():
            if kind == "plans" and retry is not None and retry > now:
                cooling[site] = min(cooling.get(site, retry), retry)
        retries = {
            site: datetime.fromtimestamp(time() + retry - now, UTC)
            for site, retry in cooling.items()
        }
        with self.delivery_lock:
            failures = {
                (site, plan): detail
                for site, plan, detail in self.db.execute(
                    "SELECT site, plan, value FROM history_state WHERE kind='verification'"
                )
            }
            targets = {
                (site, plan): name
                for site, plan, name in self.db.execute(
                    "SELECT site, plan, name FROM plan_targets WHERE beds=1"
                )
            }
        return retries, failures, targets

    def monitor(self, event):
        tab = event.get("tab")
        if type(tab) is not int or tab < 0:
            raise ValueError("Invalid tab")
        tabs = self.tabs.copy()
        if event.get("closed") is True:
            if previous := tabs.pop(tab, None):
                self.closed_scopes = self.closed_scopes | {previous[0]}
                site, view, _ = previous[0]
                record(self.db, time(), site, view, "关闭", "监控标签页已关闭")
        else:
            site, view = event["site"], event["view"]
            if site not in ("south", "diemen") or view not in ("plans", "units"):
                raise ValueError("Invalid monitor scope")
            plan = event.get("plan") if view == "units" else None
            if view == "units" and (not isinstance(plan, str) or not plan.isdecimal()):
                raise ValueError("Invalid plan")
            remaining = 0
            if "deadline" in event:
                deadline = event["deadline"]
                if type(deadline) is not int:
                    raise ValueError("Invalid retry deadline")
                remaining = min(900, max(0, deadline / 1000 - time()))
            scope = (site, view, plan)
            if (previous := tabs.get(tab)) and previous[0] != scope:
                self.closed_scopes = self.closed_scopes | {previous[0]}
            tabs[tab] = (
                scope,
                monotonic(),
                monotonic() + remaining if remaining else None,
            )
            self.closed_scopes = self.closed_scopes - {scope}
            if remaining:
                record(
                    self.db,
                    time(),
                    site,
                    view,
                    "冷却",
                    f"访问受限，预计 {local_time(time() + remaining)} 重试",
                )
            elif event.get("unsupported") is True:
                record(self.db, time(), site, view, "失败", "未找到可识别的页面结构")
        self.tabs = tabs

    def plan_monitor_status(self, site, kind, plan, checked):
        scope = (site, kind, plan if kind == "units" else None)
        age = time() - datetime.fromisoformat(checked).replace(tzinfo=UTC).timestamp()
        now = monotonic()
        related = [
            (last, retry) for key, last, retry in self.tabs.values() if key == scope
        ]
        if age < STALE_AFTER_SECONDS and any(
            retry is None and now - last < STALE_AFTER_SECONDS
            for last, retry in related
        ):
            return "上报正常"
        deadlines = [retry for _, retry in related if retry is not None and retry > now]
        if deadlines:
            return f"等待重试（约 {max(1, round((min(deadlines) - now) / 60))} 分钟）"
        if scope in self.closed_scopes or age >= STALE_AFTER_SECONDS:
            return "上报中断"
        return "上报正常"

    def observation_status(self, site):
        latest = self.latest.get(site)
        if latest is None:
            return "本次启动后尚未收到页面"
        received, details = latest
        if monotonic() - received >= STALE_AFTER_SECONDS:
            return f"观测已过期 · {details}"
        return details

    def __exit__(self, *args):
        super().__exit__(*args)
        self.db.close()


class Handler(BaseHTTPRequestHandler):
    # Apply before reading the request line, including browser preconnections.
    timeout = 5

    def log_message(self, *args):
        pass

    def do_GET(self):
        path, _, query_string = self.path.partition("?")
        if path not in ("/", "/health", "/history", "/collection"):
            self.send_error(404)
            return
        if self.headers.get("Host") != "127.0.0.1:8765":
            self.send_error(403)
            return
        html = path != "/health" or "text/html" in self.headers.get("Accept", "")
        if path in ("/history", "/collection"):
            query = parse_qs(query_string)
            site = query.get("site", [""])[0]
            number = query.get("page", ["1"])[0]
            if site not in ("", *SITES) or not re.fullmatch(r"[1-9][0-9]{0,8}", number):
                self.send_error(400)
                return
            page_number = int(number)
        self.send_response(200)
        content_type = "text/html" if html else "text/plain"
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if path == "/collection":
            rows = self.server.collection_history(site, page_number)
            self.wfile.write(render_collection(rows, site, page_number).encode())
            return
        if path == "/history":
            rows = self.server.history_page(site, page_number, PAGE_SIZE)
            self.wfile.write(render_history(rows, site, page_number).encode())
            return
        if html:
            page = render_status(
                self.server.inventory,
                self.server.listings,
                self.server.plan_monitor_status,
                self.server.history_page("", 1, 5)[:5],
                *self.server.status_context(),
                stale_after=STALE_AFTER_SECONDS,
            )
            self.wfile.write(page.encode())
            return
        lines = ["RentPulse ready · 本机服务运行中"]
        for site in ("south", "diemen"):
            lines.append(f"{site} · {self.server.observation_status(site)}")
        if self.server.inventory:
            lines.append("\n各房型最近一次成功读取（含重启前记录，UTC）")
            for (
                site,
                name,
                kind,
                state,
                seen,
                unseen,
                checked,
                plan,
            ) in self.server.inventory:
                status = (
                    f"可选 {seen} 套 · 本次未看到 {unseen} 套此前已提醒的单元"
                    if kind == "units"
                    else state
                )
                monitoring = self.server.plan_monitor_status(site, kind, plan, checked)
                lines.append(
                    f"{site} · {name} · {checked} UTC · {status} · {monitoring}"
                )
        self.wfile.write("\n".join(lines).encode())

    def do_POST(self):
        if (
            self.path != "/observe"
            or self.headers.get("Host") != "127.0.0.1:8765"
            or self.headers.get_content_type() != "application/json"
            or not re.fullmatch(
                r"chrome-extension://[a-p]{32}", self.headers.get("Origin", "")
            )
        ):
            self.send_error(403)
            return
        event = None
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 250000:
                raise ValueError
            event = json.loads(self.rfile.read(size))
            with self.server.delivery_lock:
                if event["kind"] == "monitor":
                    self.server.monitor(event)
                    count = 0
                else:
                    count = observe(self.server.db, event)
                    kind = event["kind"]
                    if kind == "verification":
                        record(
                            self.server.db,
                            time(),
                            event["site"],
                            "units",
                            "失败",
                            event["failure"],
                        )
                    else:
                        record(self.server.db, time(), event["site"], kind, "成功")
                    self.server.update_inventory()
                    if "tab" in event:
                        self.server.monitor({**event, "view": event["kind"]})
                    self.server.latest[event["site"]] = (
                        monotonic(),
                        f"{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z} · {event['kind']} · 本次通知 {count} 条",
                    )
        except (ValueError, TypeError, KeyError):
            self.record_rejection(event, "接收器拒绝观测（HTTP 422）")
            self.send_error(422)
            return
        except (RuntimeError, OSError, sqlite3.Error):
            self.record_rejection(event, "接收器处理失败（HTTP 503）")
            self.send_error(503)
            return
        if event["kind"] != "monitor":
            print(event["site"], event["kind"], "notifications:", count, flush=True)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(str(count).encode())

    def record_rejection(self, event, detail):
        if not isinstance(event, dict):
            return
        site, kind = event.get("site"), event.get("kind")
        if site not in tuple(SITES) or kind not in ("plans", "units"):
            return
        try:
            with self.server.delivery_lock:
                record(self.server.db, time(), site, kind, "失败", detail)
        except sqlite3.Error:
            print("RentPulse: could not record collection failure", flush=True)


def main():
    if sys.argv[1:] == ["--connect-telegram"]:
        try:
            setup()
        except (RuntimeError, OSError) as exc:
            sys.exit(str(exc) if isinstance(exc, RuntimeError) else "无法保存本机配置")
        except (KeyboardInterrupt, EOFError):
            sys.exit("已取消配置")
        return
    if sys.argv[1:] == ["--test"]:
        try:
            notify("测试通知 · RentPulse 通知通道已连接（这不是房源）")
        except RuntimeError as exc:
            sys.exit(str(exc))
        return
    if sys.argv[1:]:
        sys.exit("Usage: python -m rentpulse [--test | --connect-telegram]")
    if sys.platform == "win32":
        try:
            notification_account()
        except RuntimeError as exc:
            sys.exit(str(exc))
    path = Path("rentpulse.sqlite3")
    with Receiver(("127.0.0.1", 8765), path) as server:
        print("RentPulse ready · http://127.0.0.1:8765/health", flush=True)
        stop = Event()
        watchdog = Thread(target=server.watch_collection, args=(stop,))
        watchdog.start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            watchdog.join()


if __name__ == "__main__":
    main()
