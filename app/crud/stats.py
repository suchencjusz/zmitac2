from collections import Counter
from datetime import datetime
from itertools import product

from models.models import Match, MatchPlayer, Player
from sqlalchemy import extract


def get_match_dates(db) -> list[datetime]:
    return [date for (date,) in db.query(Match.date).order_by(Match.date)]


def get_match_years(db) -> list[int]:
    year = extract("year", Match.date)
    return [int(value) for (value,) in db.query(year).distinct().order_by(year.desc())]


def get_rivals(db, min_matches: int = 5) -> list[tuple[str, str, int]]:
    # pary graczy, ktorzy grali przeciwko sobie, od najczestszej; partnerzy z druzyny sie nie licza
    rows = db.query(MatchPlayer.match_id, MatchPlayer.is_winner, Player.nick).join(Player)

    matches = {}  # id meczu -> (przegrani, wygrani)
    for match_id, is_winner, nick in rows:
        matches.setdefault(match_id, ([], []))[is_winner].append(nick)

    pairs = Counter(tuple(sorted(pair)) for teams in matches.values() for pair in product(*teams))

    return [(a, b, count) for (a, b), count in pairs.most_common() if count >= min_matches]
