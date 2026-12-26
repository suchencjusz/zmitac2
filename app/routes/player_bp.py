from crud.match_player import get_player_stats, get_players_summary
from crud.player import get_all_players, get_player_by_nick
from extensions import db
from flask import Blueprint, flash, redirect, render_template, url_for
from flask_wtf.csrf import CSRFProtect
from utils.chart import elo_chart

csrf = CSRFProtect()


player_bp = Blueprint("player", __name__)


@player_bp.route("/all", methods=["GET"])
def all():
    players = get_all_players(db.session)

    players.sort(key=lambda p: p.elo, reverse=True)

    for player in players:
        player.elo = round(player.elo, 1)

    return render_template("player/all.html", players=players, summary=get_players_summary(db.session))


@player_bp.route("/info/<string:player_nick>", methods=["GET"])
def info(player_nick):
    player = get_player_by_nick(db.session, player_nick)

    if player is None:
        flash("Nie znaleziono gracza o podanym nicku", "error")
        return redirect(url_for("index.index"))

    stats = get_player_stats(db.session, player.id)
    dates = [row["match"].date for row in reversed(stats["history"])]
    chart = elo_chart(stats["elo_series"], dates) if stats["total"] else None

    return render_template("player/info.html", player=player, stats=stats, chart=chart)
