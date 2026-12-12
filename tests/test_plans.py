import pytest

from rentpulse.ourdomain import (
    ParseError,
    PlanAction,
    parse_diemen_table,
    parse_south_panel,
)

panel = """<section id="FP_Detail_20"><h2>1 Bed Superior</h2>
<table><tr><td>Bed</td><td>1</td></tr><tr><td>Bath</td><td>1</td></tr></table>
<button>CHECK AVAILABILITY</button></section>"""

table = """<table><tr><th>Floor Plan</th><th>Beds</th><th>Availability</th></tr>
<tr><td>Superior Studio</td><td>Studio</td><td><button>Check availability 1</button></td></tr>
<tr><td>1-Bedroom Loft</td><td>1</td><td><button>GET NOTIFIED</button></td></tr>
</table>"""


def test_south_panel_distinguishes_full_and_check():
    listing = parse_south_panel(panel)
    assert (listing.plan_id, listing.bedrooms, listing.action) == (
        "20",
        1,
        PlanAction.CHECK,
    )
    assert (
        parse_south_panel(panel.replace("CHECK AVAILABILITY", "Fully Booked")).action
        == PlanAction.FULL
    )


def test_studio_action_cannot_leak_into_loft():
    studio, loft = parse_diemen_table(table)
    assert (studio.bedrooms, studio.action) == (0, PlanAction.CHECK)
    assert (loft.bedrooms, loft.action, loft.plan_id) == (1, PlanAction.REGISTER, None)


@pytest.mark.parametrize(
    ("parser", "bad"),
    [
        (parse_south_panel, panel + panel),
        (parse_south_panel, panel.replace("Bed</td>", "Bath</td>")),
        (parse_diemen_table, table.replace("GET NOTIFIED", "Wait")),
        (parse_diemen_table, table.replace(">1<", ">Studio<")),
        (parse_diemen_table, table.replace("<td>1</td>", "")),
    ],
)
def test_unreliable_plan_is_unknown(parser, bad):
    with pytest.raises(ParseError):
        parser(bad)
