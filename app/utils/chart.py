# wspolrzedne wykresow; samo rysowanie (SVG) jest w szablonach

from collections import Counter
from datetime import datetime
from functools import lru_cache
from math import ceil, cos, hypot, pi, sin

BASE_ELO = 1000.0
DAYS = ("Pn", "Wt", "Śr", "Cz", "Pt", "Sb", "Nd")
MONTHS = ("Sty", "Lut", "Mar", "Kwi", "Maj", "Cze", "Lip", "Sie", "Wrz", "Paź", "Lis", "Gru")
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


def heatmap_chart(dates: list[datetime], cell: int = 26, gap: int = 4) -> dict:
    left, top = 36, 24
    counts = Counter((date.weekday(), date.hour) for date in dates)
    highest = max(counts.values())
    step = cell + gap

    return {
        "width": left + 24 * step,
        "height": top + 7 * step,
        "cell": cell,
        "hours": [(left + hour * step + cell / 2, hour) for hour in range(24)],
        "days": [(top + i * step + cell / 2, day) for i, day in enumerate(DAYS)],
        "cells": [
            {
                "x": left + hour * step,
                "y": top + i * step,
                "day": day,
                "weekday": i,
                "hour": hour,
                "count": counts[i, hour],
                "level": ceil(5 * counts[i, hour] / highest),  # 0 = brak meczow, 5 = najwiecej
            }
            for i, day in enumerate(DAYS)
            for hour in range(24)
        ],
    }


def months_chart(dates: list[datetime], width: int = 560, height: int = 220) -> dict:
    # ten sam miesiac z roznych lat liczy sie razem
    top, bottom = 24, height - 28
    counts = Counter(date.month for date in dates)
    highest = max(counts.values())
    column = width / 12
    heights = [round((bottom - top) * counts[month] / highest, 1) for month in range(1, 13)]

    return {
        "width": width,
        "height": height,
        "bottom": bottom,
        "bar_width": 30,
        "bars": [
            {
                "x": round((i + 0.5) * column, 1),
                "y": round(bottom - heights[i], 1),
                "height": heights[i],
                "label": label,
                "count": counts[i + 1],
            }
            for i, label in enumerate(MONTHS)
        ],
    }


def spring_layout(nicks: list[str], pairs: tuple, steps: int = 200) -> dict[str, list[float]]:
    # Fruchterman-Reingold: gracze sie odpychaja, a rozegrane mecze ich przyciagaja
    n = len(nicks)
    highest = max(count for _, _, count in pairs)
    pos = {nick: [cos(2 * pi * i / n), sin(2 * pi * i / n)] for i, nick in enumerate(nicks)}

    for step in range(steps):
        # lekkie sciaganie do srodka, zeby osobne grupki nie uciekly
        move = {nick: [-0.5 * x, -0.5 * y] for nick, (x, y) in pos.items()}

        def push(a: str, b: str, force: float, move=move) -> None:
            dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
            for nick, sign in ((a, 1), (b, -1)):
                move[nick][0] += sign * dx * force
                move[nick][1] += sign * dy * force

        for i, a in enumerate(nicks):
            for b in nicks[i + 1 :]:
                push(a, b, 1 / n / max(hypot(pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]), 0.01) ** 2)
        for a, b, count in pairs:
            push(a, b, -0.1 - 0.4 * count / highest)

        limit = 0.1 * (1 - step / steps)
        for nick, (dx, dy) in move.items():
            scale = min(1, limit / max(hypot(dx, dy), 0.001))
            pos[nick][0] += dx * scale
            pos[nick][1] += dy * scale

    return pos


@lru_cache(maxsize=1)  # uklad liczy sie od nowa dopiero, gdy zmienia sie mecze
def relations_chart(pairs: tuple[tuple[str, str, int], ...], width: int = 700, height: int = 560) -> dict:
    margin_x, margin_y = 95, 40
    totals = Counter()
    for a, b, count in pairs:
        totals.update({a: count, b: count})
    highest = max(count for _, _, count in pairs)

    pos = spring_layout(sorted(totals), pairs)
    xs, ys = zip(*pos.values(), strict=True)

    def scale(value: float, values: tuple, size: int, margin: int) -> float:
        span = max(values) - min(values)
        return round(margin + (size - 2 * margin) * ((value - min(values)) / span if span > 0.01 else 0.5), 1)

    nodes = {
        nick: {
            "nick": nick,
            "x": scale(x, xs, width, margin_x),
            "y": scale(y, ys, height, margin_y),
            "size": round(8 + 12 * (totals[nick] / max(totals.values())) ** 0.5, 1),
        }
        for nick, (x, y) in pos.items()
    }

    return {
        "width": width,
        "height": height,
        "nodes": list(nodes.values()),
        "lines": [
            {"a": nodes[a], "b": nodes[b], "count": count, "stroke": round(1 + 7 * count / highest, 1)}
            for a, b, count in reversed(pairs)
        ],
    }
