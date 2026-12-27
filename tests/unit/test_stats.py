from datetime import datetime

from crud.stats import get_match_dates, get_rivals
from extensions import db
from models.models import Match, MatchPlayer, Player


def add_players(*nicks):
    players = [Player(nick=nick, password="tajny-hash") for nick in nicks]
    db.session.add_all(players)
    db.session.commit()
    return players


def add_matches(count, winners, losers):
    for _ in range(count):
        match = Match(date=datetime(2025, 7, 2, 13, 0), creator_id=1, game_mode_id=1)
        match.players = [MatchPlayer(player_id=p.id, is_winner=True, elo_change=0) for p in winners]
        match.players += [MatchPlayer(player_id=p.id, is_winner=False, elo_change=0) for p in losers]
        db.session.add(match)
    db.session.commit()


def test_rivals_need_five_matches_and_ignore_who_won(test_client):
    a, b, c = add_players("a", "b", "c")
    add_matches(3, [a], [b])
    add_matches(2, [b], [a])
    add_matches(4, [a], [c])

    assert get_rivals(db.session) == [("a", "b", 5)]


def test_teammates_are_not_rivals(test_client):
    a, b, c, d = add_players("a", "b", "c", "d")
    add_matches(5, [a, b], [c, d])

    assert sorted(get_rivals(db.session)) == [("a", "c", 5), ("a", "d", 5), ("b", "c", 5), ("b", "d", 5)]


def test_match_dates(test_client):
    a, b = add_players("a", "b")
    add_matches(2, [a], [b])

    assert get_match_dates(db.session) == [datetime(2025, 7, 2, 13, 0)] * 2


def test_stats_page_with_empty_db(test_client):
    page = test_client.get("/info/stats")

    assert page.status_code == 200
    assert "Brak meczy" in page.get_data(as_text=True)


def test_stats_page_without_rivals_still_shows_other_charts(test_client):
    a, b = add_players("a", "b")
    add_matches(1, [a], [b])

    page = test_client.get("/info/stats").get_data(as_text=True)
    assert page.count("<svg") == 2


def test_stats_page_shows_charts_and_no_passwords(test_client):
    a, b = add_players("a", "b")
    add_matches(5, [a], [b])

    page = test_client.get("/info/stats").get_data(as_text=True)
    assert page.count("<svg") == 3
    assert "5 meczy</a></span>" in page
    assert "tajny-hash" not in page
