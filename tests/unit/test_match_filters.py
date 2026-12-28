from datetime import datetime

import pytest
from extensions import db
from models.models import Match, MatchPlayer, Player


@pytest.fixture
def matches(test_client):
    a, b, c, d = players = [Player(nick=nick, password="x") for nick in ("ala", "bolek", "celina", "darek")]
    db.session.add_all(players)
    db.session.commit()

    def add(date, winners, losers, is_ranked=True):
        match = Match(date=date, is_ranked=is_ranked, creator_id=1, game_mode_id=1)
        match.players = [MatchPlayer(player_id=p.id, is_winner=True, elo_change=0) for p in winners]
        match.players += [MatchPlayer(player_id=p.id, is_winner=False, elo_change=0) for p in losers]
        db.session.add(match)

    add(datetime(2025, 3, 3, 18, 30), [a], [b])  # poniedzialek
    add(datetime(2026, 3, 8, 18, 0), [b], [a])  # niedziela
    add(datetime(2026, 3, 10, 0, 15), [a, b], [c, d])  # wtorek
    add(datetime(2026, 5, 5, 12, 0), [c], [d], is_ranked=False)  # wtorek
    db.session.commit()


@pytest.mark.parametrize(
    ("query", "count"),
    [
        ("", 4),
        ("player=&rival=&year=&month=&day=&hour=&ranked=", 4),
        ("month=3", 3),
        ("month=3&year=2026", 2),
        ("day=0", 1),
        ("day=6", 1),
        ("day=1", 2),
        ("hour=18", 2),
        ("hour=0", 1),
        ("player=ala", 3),
        ("player=ala&rival=bolek", 2),  # wspolna druzyna to nie rywale
        ("player=ala&rival=bolek&day=1", 0),  # we wtorek grali tylko razem
        ("rival=celina", 2),
        ("ranked=0", 1),
        ("ranked=1", 3),
        ("player=ala&month=3&day=6&hour=18", 1),
        ("player=nie-ma-takiego", 0),
        ("month=glupoty", 4),
    ],
)
def test_filters(test_client, matches, query, count):
    page = test_client.get(f"/match/all?{query}").get_data(as_text=True)

    assert page.count('class="winners"') == count


def test_form_remembers_filters(test_client, matches):
    page = test_client.get("/match/all?player=ala&day=0").get_data(as_text=True)

    assert '<option value="ala" selected>' in page
    assert '<option value="0" selected>Pn</option>' in page


def test_stats_link_to_filtered_matches(test_client, matches):
    page = test_client.get("/info/stats").get_data(as_text=True)

    assert "/match/all?month=3" in page
    assert "/match/all?day=0&amp;hour=18" in page
    assert "/match/all?day=0&amp;hour=17" not in page  # puste pole nie jest linkiem


def test_filters_are_hidden_until_used(test_client, matches):
    assert '<details class="match-filters">' in test_client.get("/match/all").get_data(as_text=True)
    assert '<details class="match-filters" open>' in test_client.get("/match/all?month=3").get_data(as_text=True)
