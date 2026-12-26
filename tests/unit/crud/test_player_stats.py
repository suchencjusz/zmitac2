import datetime

import pytest

from crud.match_player import get_player_stats, get_players_summary
from models.models import GameMode, Match, MatchPlayer, Player


def test_get_player_stats(db_session):
    mode = GameMode(name="8-ball")
    a = Player(nick="a", password="x")
    b = Player(nick="b", password="x")
    db_session.add_all([mode, a, b])
    db_session.commit()

    for i, a_wins in enumerate([True, True, False]):
        match = Match(game_mode_id=mode.id, creator_id=a.id, date=datetime.datetime(2025, 1, 1 + i))
        db_session.add(match)
        db_session.commit()
        db_session.add_all(
            [
                MatchPlayer(match_id=match.id, player_id=a.id, is_winner=a_wins, elo_change=10 if a_wins else -10),
                MatchPlayer(match_id=match.id, player_id=b.id, is_winner=not a_wins, elo_change=-10 if a_wins else 10),
            ]
        )
    db_session.commit()

    stats = get_player_stats(db_session, a.id)

    assert (stats["total"], stats["wins"], stats["losses"]) == (3, 2, 1)
    assert stats["win_ratio"] == 66.7
    assert stats["last"]["won"] is False
    assert stats["top_opponents"] == [("b", 3)]
    assert stats["victim"][0] == "b"


def test_get_player_stats_no_matches(db_session):
    player = Player(nick="solo", password="x")
    db_session.add(player)
    db_session.commit()

    stats = get_player_stats(db_session, player.id)

    assert stats["total"] == 0
    assert stats["last"] is None
    assert stats["nemesis"] is None


def test_get_player_stats_elo_series(db_session):
    mode = GameMode(name="8-ball")
    a = Player(nick="a", password="x")
    b = Player(nick="b", password="x")
    db_session.add_all([mode, a, b])
    db_session.commit()

    for i, change in enumerate([10.04, -5.04]):
        match = Match(game_mode_id=mode.id, creator_id=a.id, date=datetime.datetime(2025, 1, 1 + i))
        db_session.add(match)
        db_session.commit()
        db_session.add_all(
            [
                MatchPlayer(match_id=match.id, player_id=a.id, is_winner=change > 0, elo_change=change),
                MatchPlayer(match_id=match.id, player_id=b.id, is_winner=change < 0, elo_change=-change),
            ]
        )
    db_session.commit()

    assert get_player_stats(db_session, a.id)["elo_series"] == pytest.approx([1000.0, 1010.04, 1005.0])


def test_get_players_summary(db_session):
    mode = GameMode(name="8-ball")
    a = Player(nick="a", password="x")
    b = Player(nick="b", password="x")
    db_session.add_all([mode, a, b])
    db_session.commit()

    for i, a_wins in enumerate([True, False, False, True, True, True, False]):
        match = Match(game_mode_id=mode.id, creator_id=a.id, date=datetime.datetime(2025, 1, 1 + i))
        db_session.add(match)
        db_session.commit()
        db_session.add_all(
            [
                MatchPlayer(match_id=match.id, player_id=a.id, is_winner=a_wins, elo_change=0),
                MatchPlayer(match_id=match.id, player_id=b.id, is_winner=not a_wins, elo_change=0),
            ]
        )
    db_session.commit()

    summary = get_players_summary(db_session)

    assert summary[a.id]["total"] == 7
    assert summary[a.id]["win_ratio"] == 57.1
    assert summary[a.id]["form"] == [False, True, True, True, False]  # 5 ostatnich, od najstarszego
    assert summary[b.id]["wins"] == 3
