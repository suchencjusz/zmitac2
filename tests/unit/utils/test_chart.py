from utils.chart import elo_chart, nice_step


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
