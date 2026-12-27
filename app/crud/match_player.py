from crud import commit_or_flush
from models.models import Match, MatchPlayer, Player
from schemas.schemas import (
    MatchPlayerCreate,
    MatchPlayerOut,
    MatchWithPlayers,
    PlayerOut,
)
from sqlalchemy import and_, extract, func, or_, select
from sqlalchemy.orm import joinedload
from utils.chart import BASE_ELO


def create_match_player(db, match_player: MatchPlayerCreate, commit=True):
    db_match_player = MatchPlayer(
        player_id=match_player.player_id,
        match_id=match_player.match_id,
        elo_change=match_player.elo_change,
        is_winner=match_player.is_winner,
    )

    db.add(db_match_player)
    commit_or_flush(db, db_match_player, commit)
    return db_match_player


# def get_match_player(db, match_player_id: int) -> MatchPlayerOut | None:
#     db_match_player = (
#         db.query(MatchPlayer).filter(MatchPlayer.id == match_player_id).first()
#     )
#     if db_match_player:
#         return MatchPlayerOut(
#             id=db_match_player.id,
#             player_id=db_match_player.player_id,
#             match_id=db_match_player.match_id,
#             elo_change=db_match_player.elo_change,
#             is_winner=db_match_player.is_winner,
#         )
#     return None


# def get_all_match_players(db) -> list[MatchPlayerOut]:
#     db_match_players = db.query(MatchPlayer).all()
#     return [
#         MatchPlayerOut(
#             id=mp.id,
#             player_id=mp.player_id,
#             match_id=mp.match_id,
#             elo_change=mp.elo_change,
#             is_winner=mp.is_winner,
#         )
#         for mp in db_match_players
#     ]


def get_match_players_by_match_id(db, match_id: int) -> list[MatchPlayerOut]:
    db_match_players = db.query(MatchPlayer).filter(MatchPlayer.match_id == match_id).all()
    return [
        MatchPlayerOut(
            id=mp.id,
            player_id=mp.player_id,
            match_id=mp.match_id,
            elo_change=mp.elo_change,
            is_winner=mp.is_winner,
        )
        for mp in db_match_players
    ]


def get_match_players_elo_changes_by_match_id(db, match_id: int) -> list[MatchPlayerOut] | None:
    # z racji z jakiegos pwoodu nie zapisduje elo_beofre i elo_after, sumuje zmieione elo :D

    base_elo = 1000.0

    match_ref = db.query(Match.id, Match.date).filter(Match.id == match_id).one_or_none()
    if not match_ref:
        return None
    target_date, target_id = match_ref.date, match_ref.id

    players_subq = db.query(MatchPlayer.player_id).filter(MatchPlayer.match_id == match_id).subquery()

    hist = (
        db.query(
            MatchPlayer.id.label("mp_id"),
            MatchPlayer.match_id.label("match_id"),
            MatchPlayer.player_id.label("player_id"),
            MatchPlayer.is_winner.label("is_winner"),
            MatchPlayer.elo_change.label("elo_change"),
            func.sum(MatchPlayer.elo_change)
            .over(
                partition_by=MatchPlayer.player_id,
                order_by=(Match.date, Match.id),
            )
            .label("cum_delta"),
        )
        .join(Match, Match.id == MatchPlayer.match_id)
        .filter(
            MatchPlayer.player_id.in_(select(players_subq.c.player_id)),
            or_(
                Match.date < target_date,
                and_(Match.date == target_date, Match.id <= target_id),
            ),
        )
        .subquery()
    )

    rows = (
        db.query(
            hist.c.match_id,
            hist.c.player_id,
            hist.c.is_winner,
            hist.c.elo_change,
            hist.c.cum_delta,
            MatchPlayer.id,
        )
        .join(MatchPlayer, MatchPlayer.id == hist.c.mp_id)
        .join(Player, Player.id == hist.c.player_id)
        .filter(hist.c.match_id == match_id)
        .add_columns(Player)
        .all()
    )

    results: list[MatchPlayerOut] = []
    for match_id_, player_id, is_winner, elo_change, cum_delta, mp_id, player in rows:
        elo_after = base_elo + float(cum_delta or 0.0)
        player_out = PlayerOut.model_validate(player).model_copy(update={"elo": round(elo_after, 1)})
        results.append(
            MatchPlayerOut(
                match_id=match_id_,
                player_id=player_id,
                is_winner=is_winner,
                elo_change=round(float(elo_change or 0.0), 1),
                player=player_out,
                id=mp_id,
            )
        )
    return results


# def get_match_players_elo_changes_by_match_id(db, match_id: int) -> list[MatchPlayerOut] | None:
#     db_match_players = (
#         db.query(MatchPlayer)
#         .options(joinedload(MatchPlayer.player))
#         .filter(MatchPlayer.match_id == match_id)
#         .all()
#     )
#
#     results: list[MatchPlayerOut] = []
#
#     for mp in db_match_players:
#         elo_change_rounded = round(mp.elo_change, 1)
#
#         player_out = PlayerOut.model_validate(mp.player) if mp.player else None
#         if player_out and getattr(player_out, "elo", None) is not None:
#             player_out = player_out.model_copy(update={"elo": round(player_out.elo, 1)})
#
#         results.append(
#             MatchPlayerOut(
#                 match_id=mp.match_id,
#                 player_id=mp.player_id,
#                 is_winner=mp.is_winner,
#                 elo_change=elo_change_rounded,
#                 player=player_out,
#                 id=mp.id,
#             )
#         )
#
#     return results


def filter_matches(query, player=None, rival=None, year=None, month=None, day=None, hour=None, ranked=None):
    # day: 0 = poniedzialek, 6 = niedziela; rival ma sens tylko jako przeciwnik gracza player

    def played(nick: str, *conditions):
        return Match.players.any(and_(MatchPlayer.player.has(nick=nick), *conditions))

    if player and rival:
        query = query.filter(
            or_(
                and_(played(player, MatchPlayer.is_winner), played(rival, ~MatchPlayer.is_winner)),
                and_(played(player, ~MatchPlayer.is_winner), played(rival, MatchPlayer.is_winner)),
            )
        )
    elif player or rival:
        query = query.filter(played(player or rival))

    # baza liczy dni od niedzieli
    dow = None if day is None else (day + 1) % 7
    for field, value in (("year", year), ("month", month), ("dow", dow), ("hour", hour)):
        if value is not None:
            query = query.filter(extract(field, Match.date) == value)

    if ranked is not None:
        query = query.filter(Match.is_ranked == bool(ranked))

    return query


def get_all_matches_with_nicknames(db, since=None, limit=None, filters=None) -> list[MatchWithPlayers]:
    # mankament nie spojosci nazw players->match_players (dupcyc to)

    query = (
        db.query(Match)
        .options(
            joinedload(Match.players).joinedload(MatchPlayer.player),
            joinedload(Match.game_mode),
        )
        .order_by(Match.date.desc(), Match.id.desc())
    )

    if since:
        query = query.filter(Match.date >= since)
    if filters:
        query = filter_matches(query, **filters)
    if limit:
        query = query.limit(limit)

    matches = query.all()

    result = []
    for match in matches:
        winners = [mp.player for mp in match.players if mp.is_winner]
        losers = [mp.player for mp in match.players if not mp.is_winner]

        match_data = MatchWithPlayers(
            id=match.id,
            date=match.date,
            is_ranked=match.is_ranked,
            additional_info=match.additional_info,
            game_mode_id=match.game_mode_id,
            game_mode=match.game_mode,
            creator_id=match.creator_id,
            winners=[PlayerOut.model_validate(w) for w in winners],
            losers=[PlayerOut.model_validate(loser) for loser in losers],
        )
        result.append(match_data)

    return result


# def get_all_matches_with_nicknames(db) -> list[MatchWithPlayers]:
#     matches = db.query(Match).order_by(Match.date.desc()).all()
#     result = []
#
#     for match in matches:
#         winners = db.query(Player).join(MatchPlayer).filter(
#             MatchPlayer.match_id == match.id,
#             MatchPlayer.is_winner == True
#         ).all()
#
#         losers = db.query(Player).join(MatchPlayer).filter(
#             MatchPlayer.match_id == match.id,
#             MatchPlayer.is_winner == False
#         ).all()
#
#         match_data = MatchWithPlayers(
#             id=match.id,
#             date=match.date,
#             is_ranked=match.is_ranked,
#             additional_info=match.additional_info,
#             game_mode_id=match.game_mode_id,
#             game_mode=match.game_mode,
#             winners=[PlayerOut.model_validate(w) for w in winners],
#             losers=[PlayerOut.model_validate(l) for l in losers]
#         )
#         result.append(match_data)
#
#     return result


def get_player_stats(db, player_id: int) -> dict:
    # statystyki liczone w pythonie, mecze jednego gracza jest ich na tyle malo, ze nie trzeba sql

    matches = (
        db.query(Match)
        .join(MatchPlayer)
        .filter(MatchPlayer.player_id == player_id)
        .options(
            joinedload(Match.players).joinedload(MatchPlayer.player),
            joinedload(Match.game_mode),
        )
        .order_by(Match.date.desc(), Match.id.desc())
        .all()
    )

    history = []
    opponents = {}  # nick -> [meczow, wygranych ze mna, przegranych ze mna]
    wins = 0
    changes = []

    for match in matches:
        me = next(mp for mp in match.players if mp.player_id == player_id)
        mine = [mp.player.nick for mp in match.players if mp.is_winner == me.is_winner]
        theirs = [mp.player.nick for mp in match.players if mp.is_winner != me.is_winner]

        wins += me.is_winner
        changes.append(me.elo_change)
        for nick in theirs:
            row = opponents.setdefault(nick, [0, 0, 0])
            row[0] += 1
            row[1 if me.is_winner else 2] += 1

        history.append(
            {
                "match": match,
                "won": me.is_winner,
                "elo_change": round(me.elo_change, 1),
                "mine": mine,
                "theirs": theirs,
            }
        )

    # ELO po kazdym meczu, od najstarszego; sumowane bez zaokraglen (jak w get_match_players_elo_changes_by_match_id)
    elo_series = [BASE_ELO]
    for change in reversed(changes):
        elo_series.append(elo_series[-1] + change)

    total = len(matches)
    by_games = sorted(opponents.items(), key=lambda o: -o[1][0])
    nemesis = max(opponents.items(), key=lambda o: o[1][2], default=None)
    victim = max(opponents.items(), key=lambda o: o[1][1], default=None)

    return {
        "total": total,
        "wins": wins,
        "losses": total - wins,
        "win_ratio": round(100 * wins / total, 1) if total else 0,
        "last": history[0] if history else None,
        "top_opponents": [(nick, row[0]) for nick, row in by_games[:3]],
        "nemesis": nemesis if nemesis and nemesis[1][2] else None,
        "victim": victim if victim and victim[1][1] else None,
        "history": history,
        "elo_series": elo_series,
    }


def get_players_summary(db) -> dict[int, dict]:
    # jedno zapytanie dla wszystkich graczy: liczba meczow, wygrane i forma (5 ostatnich, od najstarszego)

    rows = (
        db.query(MatchPlayer.player_id, MatchPlayer.is_winner)
        .join(Match, Match.id == MatchPlayer.match_id)
        .order_by(Match.date.desc(), Match.id.desc())
        .all()
    )

    summary = {}
    for player_id, is_winner in rows:
        row = summary.setdefault(player_id, {"total": 0, "wins": 0, "form": []})
        row["total"] += 1
        row["wins"] += is_winner
        if len(row["form"]) < 5:
            row["form"].insert(0, is_winner)

    for row in summary.values():
        row["win_ratio"] = round(100 * row["wins"] / row["total"], 1)

    return summary
