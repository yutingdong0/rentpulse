import json
import socket
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from rentpulse import __main__ as receiver
from rentpulse.alerts import observe


def test_browser_to_receiver(monkeypatch):
    delivered = []
    now = [1000]
    monkeypatch.setattr(receiver, "monotonic", lambda: now[0])
    monkeypatch.setattr(
        receiver, "observe", lambda db, e: observe(db, e, delivered.append)
    )
    with receiver.Receiver(("127.0.0.1", 0), ":memory:") as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def post(origin, html, **fields):
            conn = HTTPConnection(*server.server_address, timeout=3)
            body = json.dumps(
                {"site": "diemen", "kind": "plans", "html": html, **fields}
            )
            conn.request(
                "POST",
                "/observe",
                body,
                {
                    "Origin": origin,
                    "Host": "127.0.0.1:8765",
                    "Content-Type": "application/json",
                },
            )
            response = conn.getresponse()
            response.read()
            conn.close()
            return response.status

        try:
            origin = "chrome-extension://" + "a" * 32
            html = """<table><tr><th>Floor Plan</th><th>Bed</th><th>Availability</th><th>Image</th></tr>
            <tr><td>1-Bedroom Loft</td><td>1</td><td><button>Check availability 1</button></td><td></td></tr></table>"""
            assert post("https://example.invalid", html) == 403
            with socket.create_connection(server.server_address) as idle:
                idle.sendall(b"GET /health HTTP/1.1\r\n")
                health = HTTPConnection(*server.server_address, timeout=2)
                health.request("GET", "/health", headers={"Host": "127.0.0.1:8765"})
                body = health.getresponse().read().decode()
                assert "RentPulse ready" in body
                assert "diemen · 本次启动后尚未收到页面" in body
                health.close()
                with ThreadPoolExecutor(max_workers=2) as pool:
                    requests = [pool.submit(post, origin, html) for _ in range(2)]
                    assert [r.result() for r in requests] == [200, 200]
            assert post(origin, "<html></html>") == 422
            assert post(origin, html) == 200
            with closing(HTTPConnection(*server.server_address, timeout=2)) as conn:
                conn.request(
                    "GET", "/collection?site=diemen", headers={"Host": "127.0.0.1:8765"}
                )
                response = conn.getresponse()
                history = response.read().decode()
                assert response.status == 200
                assert "采集历史" in history
                assert "接收器拒绝观测（HTTP 422）" in history
                assert "成功" in history
            assert len(delivered) == 1
            assert "Loft" in delivered[0]
            health = HTTPConnection(*server.server_address, timeout=2)
            health.request("GET", "/health", headers={"Host": "127.0.0.1:8765"})
            body = health.getresponse().read().decode()
            health.close()
            assert "diemen · 1-Bedroom Loft" in body
            assert "观测已过期" not in body
            now[0] += receiver.STALE_AFTER_SECONDS
            assert post(origin, "<html></html>") == 422
            health = HTTPConnection(*server.server_address, timeout=2)
            health.request("GET", "/health", headers={"Host": "127.0.0.1:8765"})
            body = health.getresponse().read().decode()
            health.close()
            assert "diemen · 观测已过期" in body
            assert "diemen · 1-Bedroom Loft" in body
            fixture = Path(__file__).parent / "fixtures" / "south.html"
            assert (
                post(
                    origin,
                    fixture.read_text(encoding="utf-8"),
                    site="south",
                    kind="units",
                    plan="20",
                    property="187334",
                    beds=1,
                )
                == 200
            )
            server.monitor(
                {
                    "site": "south",
                    "view": "plans",
                    "tab": 123,
                    "deadline": int((receiver.time() + 900) * 1000),
                }
            )
            health = HTTPConnection(*server.server_address, timeout=2)
            health.request(
                "GET",
                "/health",
                headers={"Host": "127.0.0.1:8765", "Accept": "text/html"},
            )
            response = health.getresponse()
            assert response.headers["Content-Type"] == "text/html; charset=utf-8"
            body = response.read().decode()
            health.close()
            assert "<td>A<small><a" in body
            assert "€2150" in body
            assert "列表页冷却中" in body
            assert "上次观测 · 可租状态待确认" in body
            assert (
                "availableunits.aspx?myOlePropertyId=187334&amp;floorPlans=20" in body
            )

            server.monitor({"tab": 123, "closed": True})

            def health_text():
                with closing(HTTPConnection(*server.server_address, timeout=2)) as conn:
                    conn.request("GET", "/health", headers={"Host": "127.0.0.1:8765"})
                    return conn.getresponse().read().decode()

            south_plans = [
                f'<section id="FP_Detail_{plan}"><h2>{name}</h2><table>'
                "<tr><td>Bed</td><td>1</td></tr><tr><td><button>Fully booked</button></td></tr>"
                "</table></section>"
                for plan, name in [(101, "1 Bedroom"), (102, "1 Bed Superior")]
            ]
            for panel in south_plans:
                assert post(origin, panel, site="south", tab=7) == 200
            assert health_text().count("fully booked · 上报正常") == 2
            wall_time = receiver.time()
            monkeypatch.setattr(receiver, "time", lambda: wall_time)
            assert (
                post(
                    origin,
                    "",
                    kind="monitor",
                    site="south",
                    view="plans",
                    tab=7,
                    deadline=int((wall_time + 900) * 1000),
                )
                == 200
            )
            assert health_text().count("等待重试（约 15 分钟）") == 2
            assert post(origin, "", kind="monitor", tab=7, closed=True) == 200
            assert health_text().count("fully booked · 上报中断") == 2
            for panel in south_plans:
                assert post(origin, panel, site="south", tab=8) == 200
            assert health_text().count("fully booked · 上报正常") == 2
            with server.delivery_lock:
                server.monitor(
                    {
                        "site": "south",
                        "view": "units",
                        "plan": "20",
                        "tab": 321,
                        "deadline": int((receiver.time() + 900) * 1000),
                    }
                )
            assert "south" not in server.status_context()[0]
            with closing(HTTPConnection(*server.server_address, timeout=2)) as conn:
                conn.request(
                    "GET",
                    "/health",
                    headers={"Host": "127.0.0.1:8765", "Accept": "text/html"},
                )
                body = conn.getresponse().read().decode()
            assert '<p class="badge ok">监控正常</p>' in body
            assert "部分上报中断" not in body
            assert "上次成功查询房号 · " in body
        finally:
            server.shutdown()
            thread.join()


def test_status_history_pages():
    with receiver.Receiver(("127.0.0.1", 0), ":memory:") as server:
        server.db.executemany(
            """INSERT INTO observations(site, plan, kind, name, state, checked)
               VALUES (?, ?, 'plans', ?, ?, CURRENT_TIMESTAMP)""",
            [
                ("south", "101", "1 Bed Superior", "fully booked"),
                ("south", "102", "Superior Studio", "check availability"),
            ],
        )
        server.update_inventory()
        server.db.executemany(
            "INSERT INTO history(site, name, detail) VALUES (?,?,?)",
            [("south", "Superior", f"Event {n:02d}") for n in range(25)]
            + [("diemen", "Loft", "Diemen event")],
        )
        with server.db:
            server.db.execute("UPDATE history SET previous_check = checked")
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def get(path):
            with closing(HTTPConnection(*server.server_address, timeout=2)) as conn:
                conn.request("GET", path, headers={"Host": "127.0.0.1:8765"})
                response = conn.getresponse()
                return response.status, response.read().decode()

        try:
            status, body = get("/")
            assert status == 200
            assert "Diemen event" in body and "Event 21" in body
            assert "Event 20" not in body
            assert "<summary>房型监控明细</summary>" in body
            summary = body.split("<details", 1)[0]
            assert "目标一居室" in summary
            assert "1 Bed Superior" in summary and "已订满" in summary
            assert "Superior Studio" not in summary
            assert "房源状态未知" in summary

            status, body = get("/history?site=south")
            assert status == 200
            assert "Diemen event" not in body
            assert "Event 24" in body and "Event 05" in body
            assert "Event 04" not in body
            assert "上次同类成功检查" in body
            assert "site=south&amp;page=2" in body

            status, body = get("/history?site=south&page=2")
            assert status == 200
            assert "Event 04" in body and "Event 00" in body
            assert "Event 05" not in body
            assert "上一页" in body and "下一页" not in body
            assert get("/history?site=other&page=0")[0] == 400
        finally:
            server.shutdown()
            thread.join()


def test_collection_retries_failed_delivery_without_resending_success(monkeypatch):
    from rentpulse.monitoring import GAP_SECONDS, record

    start = 1_800_000_000
    now = [start + GAP_SECONDS]
    monkeypatch.setattr(receiver, "time", lambda: now[0])
    with receiver.Receiver(("127.0.0.1", 0), ":memory:") as server:
        record(server.db, start, "south", "plans", "成功")
        delivered = []

        def unavailable(_message):
            raise RuntimeError("offline")

        try:
            server.check_collection(unavailable)
        except RuntimeError as exc:
            assert str(exc) == "offline"
        assert server.collection_history("south", 1)[0][-1] == 1
        server.check_collection(delivered.append)
        server.check_collection(delivered.append)
        assert len(delivered) == 1
        assert "South East" in delivered[0]
        record(server.db, now[0], "south", "plans", "成功")
        server.check_collection(delivered.append)
        assert len(delivered) == 2
        assert "已恢复" in delivered[1]
