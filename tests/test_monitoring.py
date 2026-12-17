from rentpulse.status import render_collection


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
