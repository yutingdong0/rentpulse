"""Render the local status and history pages."""

import re
from datetime import UTC, datetime
from html import escape
from zoneinfo import ZoneInfo

from .alerts import SITES, results_url
from .monitoring import SITES as COLLECTION_SITES
from .monitoring import local_time

PAGE_SIZE = 20
AMSTERDAM = ZoneInfo("Europe/Amsterdam")
STATES = {
    "check availability": "可查看房源",
    "fully booked": "已订满",
    "get notified": "可登记通知",
    "listed": "已读取结果页",
}
FURNISHING = {"furnished": "带家具", "unfurnished": "不带家具"}
ONE_BED = re.compile(r"\b1[- ]+bed(?:room)?s?\b", re.IGNORECASE)


def _utc(timestamp):
    return datetime.fromisoformat(timestamp).replace(tzinfo=UTC)


def _local(timestamp):
    return _utc(timestamp).astimezone(AMSTERDAM).strftime("%Y-%m-%d %H:%M:%S %Z")


def render_status(
    inventory,
    units,
    monitor_status,
    history,
    retries,
    failures,
    targets,
    *,
    stale_after,
):
    now = datetime.now(UTC)
    cards = []
    plan_sections = []
    for site, (_, location, base) in SITES.items():
        observations = [row for row in inventory if row[0] == site]
        latest = max(
            (row[6] for row in observations if row[2] == "plans"), default=None
        )
        latest_label = _local(latest) if latest else "尚无成功读取"
        retry = retries.get(site)
        if latest and monitor_status(site, "plans", None, latest) == "上报正常":
            status = "监控正常"
        elif retry:
            retry_label = retry.astimezone(AMSTERDAM).strftime("%m-%d %H:%M %Z")
            status = f"列表页冷却中 · 预计最早 {retry_label} 重试"
        elif latest:
            status = "列表页监控中断"
        else:
            status = "等待列表页更新"
        tone = "ok" if status == "监控正常" else "notice"
        official = base + "floorplans.aspx"
        target_ids = {
            name: plan for (source, plan), name in targets.items() if source == site
        }
        target_rows = {}
        plan_rows = []
        for _, name, kind, state, seen, _, checked, plan in observations:
            monitoring = monitor_status(site, kind, plan, checked)
            target_id = target_ids.get(name)
            if target_id is not None or ONE_BED.search(name):
                target_rows.setdefault(name, {})[kind] = (
                    state,
                    seen,
                    checked,
                    plan,
                    monitoring,
                )
            detail = monitoring
            if kind == "units":
                detail = failures.get((site, plan)) or "房号明细"
            plan_rows.append(
                f"<tr><td>{escape(name)}</td><td>{escape(STATES.get(state, state))}</td>"
                f"<td>{_local(checked)}</td><td>{escape(detail)}</td></tr>"
            )
        summaries = []
        for name, records in sorted(target_rows.items()):
            catalogue = records.get("plans")
            result = records.get("units")
            observation = catalogue or result
            if result and (catalogue is None or catalogue[0] == "check availability"):
                observation = result
            state, seen, checked, plan, monitoring = observation
            target_id = target_ids.get(name) or (plan if plan.isdecimal() else None)
            failure = failures.get((site, target_id or plan))
            label = STATES.get(state, state)
            if state == "listed" and seen is not None:
                label = f"结果页观测到 {seen} 套"
            uncertain = retry or failure or monitoring != "上报正常"
            if catalogue and catalogue[0] == "check availability" and result is None:
                label = "官网开放查询 · 房源待核实"
            if uncertain:
                label = f"上次观测 · {label}"
            link = results_url(site, target_id) if target_id else official
            if result:
                detail = f"上次成功查询房号 · {_local(result[2])}"
                if failure:
                    detail += f" · 核查失败 · {failure}"
            else:
                detail = (
                    f"列表页最后成功读取 · {_local(checked)} · {failure or monitoring}"
                )
            summaries.append(
                f"<li><h3>{escape(name)}</h3><p>{escape(label)}</p>"
                f"<small>{escape(detail)}</small>"
                f'<a href="{escape(link)}">到官网核实</a></li>'
            )
        summary = (
            '<ul class="target-plans">' + "".join(summaries) + "</ul>"
            if summaries
            else '<p class="muted">尚无已确认的一居室户型 · 房源状态未知</p>'
        )
        cards.append(
            f'<article class="card"><h2>{escape(location)}</h2>'
            f'<p class="badge {tone}">{status}</p>'
            f'<p class="muted">列表页最后成功读取 · {latest_label}</p>'
            f"<h3>目标一居室</h3>{summary}"
            f'<a href="{escape(official)}">查看官方房型</a></article>'
        )
        plan_sections.append(
            table(
                escape(location),
                ("房型", "最近状态", "最后成功读取", "监控状态"),
                "".join(plan_rows),
                "尚无房型记录",
            )
        )

    unit_rows = []
    for source, plan, name, number, furnishing, rent, checked in sorted(
        units,
        key=lambda row: (row[:2] not in targets, SITES[row[0]][1], row[2], row[3]),
    ):
        rent_label = f"€{escape(rent)}" if rent is not None else "未显示"
        failure = failures.get((source, plan))
        stale = (now - _utc(checked)).total_seconds() >= stale_after
        interrupted = monitor_status(source, "units", plan, checked) != "上报正常"
        note = ""
        if failure:
            note = (
                f'<small class="notice">核查失败 · {escape(failure)} · 上次观测</small>'
            )
        elif source in retries or stale or interrupted:
            note = '<small class="notice">上次观测 · 可租状态待确认</small>'
        unit_rows.append(
            f'<tr><td>{escape(number)}<small><a href="{escape(results_url(source, plan))}">'
            "查看官方结果</a></small></td>"
            f"<td>{escape(name)}<small>{escape(SITES[source][1])}</small></td>"
            f"<td>{FURNISHING.get(furnishing, '未显示')}</td><td>{rent_label}</td>"
            f"<td>{_local(checked)}{note}</td></tr>"
        )
    return layout(
        "房源总览",
        "overview",
        '<div class="grid">'
        + "".join(cards)
        + "</div>"
        + '<section class="card">'
        + table(
            "最近观测到的房源",
            ("房号与链接", "房型", "家具", "基础租金", "上次成功查询房号"),
            "".join(unit_rows),
            "尚未观测到可显示的具体房源",
        )
        + '<p class="muted">可租状态以官网为准。</p></section>'
        + '<details class="card"><summary>房型监控明细</summary>'
        + "".join(plan_sections)
        + "</details>"
        + '<section class="card"><h2>近期变化</h2>'
        + history_table(history, include_previous=False)
        + '<p><a href="/history">查看全部历史 →</a></p></section>',
    )


def history_table(rows, *, include_previous):
    result = []
    for source, name, detail, checked, previous in rows:
        event = escape(detail)
        if include_previous and previous:
            event += (
                "<details><summary>上次同类成功检查</summary>"
                f"<small>{_local(previous)}</small></details>"
            )
        result.append(
            f"<tr><td>{_local(checked)}</td><td>{escape(SITES[source][1])}</td>"
            f"<td>{escape(name)}</td><td>{event}</td></tr>"
        )
    return table(
        "", ("检查时间", "项目", "房型", "事件"), "".join(result), "此页暂无记录"
    )


def render_collection(rows, site, page):
    filters = []
    for value, label in [("", "全部项目"), *COLLECTION_SITES.items()]:
        current = ' aria-current="true"' if value == site else ""
        filters.append(
            f'<a href="/collection?site={value}"{current}>{escape(label)}</a>'
        )
    pagination = []
    if page > 1:
        pagination.append(
            f'<a href="/collection?site={site}&amp;page={page - 1}">上一页</a>'
        )
    pagination.append(f"<span>第 {page} 页</span>")
    if len(rows) > PAGE_SIZE:
        pagination.append(
            f'<a href="/collection?site={site}&amp;page={page + 1}">下一页</a>'
        )
    entries = []
    for checked, source, scope, outcome, detail, pending in rows[:PAGE_SIZE]:
        scope_label = "房型列表" if scope == "plans" else "单元结果"
        note = escape(detail).replace("\n", "<br>")
        if pending:
            note += "<small>通知待发送</small>"
        entries.append(
            f"<tr><td>{local_time(checked)}</td><td>{escape(COLLECTION_SITES[source])}</td>"
            f"<td>{scope_label}</td><td>{escape(outcome)}</td><td>{note}</td></tr>"
        )
    return layout(
        "采集历史",
        "collection",
        '<section class="card"><nav aria-label="项目筛选">'
        + "".join(filters)
        + '</nav><p class="muted">最近 7 天 · 阿姆斯特丹时间</p>'
        + table(
            "采集记录",
            ("时间", "项目", "范围", "状态", "详情"),
            "".join(entries),
            "暂无采集记录",
        )
        + '<nav aria-label="历史分页">'
        + "".join(pagination)
        + "</nav></section>",
    )


def render_history(rows, site, page):
    filters = []
    for value, label in [
        ("", "全部项目"),
        *((key, info[1]) for key, info in SITES.items()),
    ]:
        current = ' aria-current="true"' if value == site else ""
        filters.append(f'<a href="/history?site={value}"{current}>{escape(label)}</a>')
    pagination = []
    if page > 1:
        pagination.append(
            f'<a href="/history?site={site}&amp;page={page - 1}">上一页</a>'
        )
    pagination.append(f"<span>第 {page} 页</span>")
    if len(rows) > PAGE_SIZE:
        pagination.append(
            f'<a href="/history?site={site}&amp;page={page + 1}">下一页</a>'
        )
    return layout(
        "变化历史",
        "history",
        '<section class="card"><nav aria-label="项目筛选">'
        + "".join(filters)
        + "</nav>"
        + '<p class="muted">时间为阿姆斯特丹当地时间。变化发生在相邻检查之间。</p>'
        + history_table(rows[:PAGE_SIZE], include_previous=True)
        + '<nav aria-label="历史分页">'
        + "".join(pagination)
        + "</nav></section>",
    )


def layout(title, active, body):
    collection = ' aria-current="page"' if active == "collection" else ""
    overview = ' aria-current="page"' if active == "overview" else ""
    history = ' aria-current="page"' if active == "history" else ""
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · RentPulse</title>
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: #f1f5f4; color: #172f30; font: 16px/1.55 system-ui, sans-serif; }}
header {{ background: white; border-bottom: 1px solid #d5e0dc; }}
header > div, main {{ max-width: 76rem; margin: auto; padding: 1rem; }}
header > div {{ display: flex; align-items: center; justify-content: space-between; gap: .5rem; flex-wrap: wrap; }}
h1 {{ margin: .5rem 0 1rem; font-size: clamp(1.75rem, 4vw, 2.5rem); }}
h2 {{ margin: 0 0 .5rem; font-size: 1.2rem; }}
h3 {{ margin: .75rem 0 .25rem; font-size: 1rem; }}
p {{ margin: .5rem 0; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 20rem), 1fr)); gap: .75rem; }}
.card {{ min-width: 0; background: white; border: 1px solid #d5e0dc; border-radius: .75rem; padding: 1rem; }}
main > .card {{ margin-top: .75rem; }}
table {{ width: 100%; border-collapse: collapse; }}
caption {{ text-align: left; font-weight: 700; font-size: 1.125rem; margin-bottom: .5rem; }}
th, td {{ padding: .55rem; border-bottom: 1px solid #d5e0dc; text-align: left; vertical-align: top; }}
th {{ background: #edf5f2; }}
small {{ display: block; color: #49615e; }}
a {{ color: #075d4a; text-underline-offset: .15em; }}
summary {{ cursor: pointer; font-weight: 600; }}
.scroll {{ overflow-x: auto; margin: .5rem 0; }}
.scroll td:first-child a {{ white-space: nowrap; }}
.target-plans {{ list-style: none; margin: 0 0 .75rem; padding: 0; }}
.target-plans li {{ border-top: 1px solid #d5e0dc; padding: .5rem 0; }}
.target-plans h3, .target-plans p {{ margin: 0; }}
:focus-visible {{ outline: 2px solid #075d4a; outline-offset: 3px; }}
nav {{ display: flex; gap: .35rem; flex-wrap: wrap; align-items: center; }}
nav a, nav span {{ padding: .4rem .65rem; }}
nav a[aria-current] {{ background: #e2f1e9; border-radius: .35rem; font-weight: 700; }}
.muted {{ color: #49615e; }}
.badge {{ display: inline-block; border-radius: .35rem; padding: .15rem .45rem; font-weight: 600; }}
.ok {{ background: #e2f1e9; color: #07533f; }}
.notice {{ color: #754600; }}
.badge.notice {{ background: #fff1d2; }}
</style></head><body>
<header><div><strong>RentPulse</strong><nav aria-label="主导航">
<a href="/"{overview}>总览</a><a href="/history"{history}>历史</a>
<a href="/collection"{collection}>采集历史</a>
</nav></div></header>
<main><h1>{title}</h1>{body}</main></body></html>"""


def table(title, columns, rows, empty):
    headers = "".join(f'<th scope="col">{column}</th>' for column in columns)
    caption = f"<caption>{title}</caption>" if title else ""
    label = f' aria-label="{title}"' if title else ' aria-label="变化历史"'
    if not rows:
        rows = f'<tr><td colspan="{len(columns)}">{empty}</td></tr>'
    return (
        f'<div class="scroll" role="region" tabindex="0"{label}><table>{caption}'
        f"<thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table></div>"
    )
