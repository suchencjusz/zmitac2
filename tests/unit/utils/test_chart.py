from datetime import datetime

from utils.chart import elo_chart, heatmap_chart, months_chart, nice_step, relations_chart


def test_nice_step():
    assert nice_step(180, 5) == 50
    assert nice_step(30, 5) == 10


def test_elo_chart_single_match():
    chart = elo_chart([1000.0, 1019.0])

    assert len(chart["points"]) == 2
    assert chart["squares"] is True
    assert chart["min"]["value"] == 1000.0
    assert chart["max"]["value"] == 1019.0
    # kazdy punkt miesci sie w obszarze wykresu
    assert all(chart["left"] <= x <= chart["right"] and chart["top"] <= y <= chart["bottom"] for x, y in chart["points"])


def test_elo_chart_many_matches_has_no_squares():
    chart = elo_chart([1000.0 + (i % 7) for i in range(100)])

    assert chart["squares"] is False


def test_heatmap_counts_day_and_hour():
    # 2025-07-02 to sroda
    chart = heatmap_chart([datetime(2025, 7, 2, 13, 22)] * 10 + [datetime(2025, 7, 7, 15, 0)])

    assert [hour for _, hour in chart["hours"]] == list(range(24))
    assert len(chart["cells"]) == 7 * 24
    cells = {(c["day"], c["hour"]): (c["count"], c["level"]) for c in chart["cells"] if c["count"]}
    # najwiecej meczow = najjasniejszy kolor, a pojedynczy mecz tez musi byc widoczny
    assert cells == {("Śr", 13): (10, 5), ("Pn", 15): (1, 1)}


def test_months_chart_sums_the_same_month_from_all_years():
    chart = months_chart([datetime(2024, 1, 5), datetime(2025, 1, 6), datetime(2025, 12, 1)])

    assert [b["label"] for b in chart["bars"]][:2] == ["Sty", "Lut"]
    assert [b["count"] for b in chart["bars"]] == [2] + [0] * 10 + [1]
    assert chart["bars"][1]["height"] == 0


def test_relations_chart_fits_all_players():
    # druga para nie jest polaczona z reszta, nie moze uciec poza wykres
    chart = relations_chart((("ala", "ola", 10), ("ala", "ela", 5), ("jan", "iga", 5)))

    assert sorted(n["nick"] for n in chart["nodes"]) == ["ala", "ela", "iga", "jan", "ola"]
    assert all(0 < n["x"] < chart["width"] and 0 < n["y"] < chart["height"] for n in chart["nodes"])
    assert len({(n["x"], n["y"]) for n in chart["nodes"]}) == 5
    # najgrubsza linia na wierzchu, czyli ostatnia
    assert [line["count"] for line in chart["lines"]] == [5, 5, 10]
    assert chart["lines"][0]["stroke"] < chart["lines"][-1]["stroke"]


def test_relations_chart_single_pair():
    a, b = relations_chart((("ala", "ola", 5),))["nodes"]

    assert (a["x"], a["y"]) != (b["x"], b["y"])
