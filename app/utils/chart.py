# wspolrzedne wykresu ELO; samo rysowanie (SVG) jest w szablonie

BASE_ELO = 1000.0
STEPS = (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000)


def nice_step(span: float, ticks: int) -> int:
    # najmniejszy "okragly" krok, przy ktorym siatka ma nie wiecej niz ticks linii
    return next((s for s in STEPS if span / s <= ticks), STEPS[-1])


def date_label(dates: list | None, i: int) -> str:
    if i == 0:
        return "start"
    return dates[i - 1].strftime("%d.%m.%y") if dates else ""


def elo_chart(series: list[float], dates: list | None = None, width: int = 700, height: int = 340) -> dict:
    # series: ELO przed pierwszym meczem (1000) i po kazdym kolejnym meczu
    # dates: daty kolejnych meczow (o jeden mniej niz series), do podpisow osi X
    left, right, top, bottom = 60, 20, 14, 62
    n = len(series) - 1

    lowest, highest = min(min(series), BASE_ELO), max(max(series), BASE_ELO)
    step = nice_step(highest - lowest, 5)
    low = int(lowest // step * step)
    high = int(-(-highest // step) * step)
    # miejsce na podpisy minimum i maksimum, zeby nie wchodzily na brzeg wykresu
    if lowest - low < step * 0.4:
        low -= step
    if high - highest < step * 0.4:
        high += step

    def x(i: float) -> float:
        return round(left + (width - left - right) * i / n, 1)

    def y(value: float) -> float:
        return round(top + (height - top - bottom) * (high - value) / (high - low), 1)

    points = [(x(i), y(value)) for i, value in enumerate(series)]

    x_step = nice_step(n, 6)
    lo, hi = series.index(min(series)), series.index(max(series))

    return {
        "width": width,
        "height": height,
        "left": left,
        "right": width - right,
        "top": top,
        "bottom": height - bottom,
        "line": " ".join(f"{px},{py}" for px, py in points),
        "points": points,
        # przy duzej liczbie meczow kwadraciki by sie zlewaly
        "squares": n <= 40,
        "grid_y": [(y(v), v) for v in range(low, high + 1, step)],
        "grid_x": [(x(i), i, date_label(dates, i)) for i in range(0, n + 1, x_step)],
        "base_y": y(BASE_ELO),
        "min": {"x": points[lo][0], "y": points[lo][1], "value": round(series[lo], 1), "match": lo},
        "max": {"x": points[hi][0], "y": points[hi][1], "value": round(series[hi], 1), "match": hi},
    }
