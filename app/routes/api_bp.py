import json
from collections import Counter

from crud.match_player import filter_matches, get_player_stats, get_players_summary
from crud.player import get_player_by_nick
from crud.stats import get_match_dates, get_rivals
from extensions import get_db
from flask import Blueprint, abort, current_app, render_template, request
from models.models import Match, MatchPlayer, Player
from sqlalchemy.orm import joinedload
from werkzeug.exceptions import HTTPException

api_bp = Blueprint("api", __name__)

# dozwolone zakresy parametrow /api/matches
RANGES = {
    "year": (1, 9999),
    "month": (1, 12),
    "day": (0, 6),
    "hour": (0, 23),
    "ranked": (0, 1),
    "limit": (1, 200),
    "offset": (0, 1_000_000),
}


# odpowiedzi sa skladane recznie, zeby haslo ani info gracza nigdy sie w nich nie znalazly


def player_json(player: Player, summary: dict) -> dict:
    row = summary.get(player.id, {"total": 0, "wins": 0, "win_ratio": 0})
    return {
        "id": player.id,
        "nick": player.nick,
        "elo": round(player.elo, 1),
        "matches": row["total"],
        "wins": row["wins"],
        "win_ratio": row["win_ratio"],
    }


def match_json(match: Match) -> dict:
    def team(won: bool) -> list[dict]:
        return [
            {"nick": mp.player.nick, "elo_change": round(mp.elo_change, 1)}
            for mp in match.players
            if mp.is_winner == won
        ]

    return {
        "id": match.id,
        "date": match.date.isoformat(timespec="seconds"),
        "is_ranked": match.is_ranked,
        "game_mode": match.game_mode.name,
        "additional_info": match.additional_info,
        "winners": team(True),
        "losers": team(False),
    }


def read_match_params() -> dict:
    params = {}
    for name, value in request.args.items():
        if name in ("player", "rival"):
            params[name] = value
            continue
        if name not in RANGES:
            abort(400, f"Nieznany parametr {name}")

        low, high = RANGES[name]
        params[name] = request.args.get(name, type=int)
        if params[name] is None or not low <= params[name] <= high:
            abort(400, f"Parametr {name} musi być liczbą od {low} do {high}")
    return params


@api_bp.errorhandler(HTTPException)
def api_error(error):
    return {"error": error.description}, error.code


@api_bp.route("", methods=["GET"])
def docs():
    with current_app.open_resource("static/openapi.json") as file:
        return render_template("info/api.html", spec=json.load(file))


@api_bp.route("/openapi.json", methods=["GET"])
def openapi():
    return current_app.send_static_file("openapi.json")


@api_bp.route("/players", methods=["GET"])
def players():
    summary = get_players_summary(get_db())
    ranking = get_db().query(Player).order_by(Player.elo.desc(), Player.nick)
    return {"players": [player_json(player, summary) for player in ranking]}


@api_bp.route("/players/<path:nick>", methods=["GET"])
def player(nick):
    found = get_player_by_nick(get_db(), nick)
    if found is None:
        abort(404, "Nie znaleziono gracza")

    stats = get_player_stats(get_db(), found.id)
    # pierwsza wartosc elo_series to ELO sprzed pierwszego meczu
    history = zip(reversed(stats["history"]), stats["elo_series"][1:], strict=True)

    return player_json(found, get_players_summary(get_db())) | {
        "elo_history": [
            {
                "match_id": row["match"].id,
                "date": row["match"].date.isoformat(timespec="seconds"),
                "elo": round(elo, 1),
            }
            for row, elo in history
        ]
    }


@api_bp.route("/matches", methods=["GET"])
def matches():
    params = read_match_params()
    limit, offset = params.pop("limit", 50), params.pop("offset", 0)

    query = filter_matches(get_db().query(Match), **params)
    page = (
        query.options(joinedload(Match.players).joinedload(MatchPlayer.player), joinedload(Match.game_mode))
        .order_by(Match.date.desc(), Match.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return {"total": query.count(), "limit": limit, "offset": offset, "matches": [match_json(m) for m in page]}


@api_bp.route("/matches/<int:match_id>", methods=["GET"])
def match(match_id):
    found = get_db().get(Match, match_id)
    if found is None:
        abort(404, "Nie znaleziono meczu")
    return match_json(found)


@api_bp.route("/stats", methods=["GET"])
def stats():
    dates = get_match_dates(get_db())
    hours = Counter((date.weekday(), date.hour) for date in dates)
    months = Counter(date.month for date in dates)

    return {
        "total": len(dates),
        "hours": [{"day": day, "hour": hour, "matches": n} for (day, hour), n in sorted(hours.items())],
        "months": [{"month": month, "matches": n} for month, n in sorted(months.items())],
        "rivals": [{"players": [a, b], "matches": n} for a, b, n in get_rivals(get_db())],
    }
