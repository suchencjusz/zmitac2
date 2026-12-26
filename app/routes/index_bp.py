import datetime
from typing import TYPE_CHECKING

from crud.match import get_last_match
from crud.match_player import get_all_matches_with_nicknames
from extensions import db, generate_elegant_datetime_ago
from flask import Blueprint, render_template
from flask_wtf.csrf import CSRFProtect
from models.models import Match, Player

if TYPE_CHECKING:
    from schemas.schemas import MatchOut

csrf = CSRFProtect()


index_bp = Blueprint("index", __name__)


@index_bp.route("/", methods=["GET"])
def index():
    last_match: MatchOut = get_last_match(db.session)
    last_match_str: str = ""

    if last_match:
        last_match_str = generate_elegant_datetime_ago(last_match.date)

    today = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    return render_template(
        "index.html",
        last_match_str=last_match_str,
        matches_today_count=Match.query.filter(Match.date >= today).count(),
        matches_today=get_all_matches_with_nicknames(db.session, since=today, limit=5),
        top_player=Player.query.order_by(Player.elo.desc()).first(),
        players_count=Player.query.count(),
        judges_count=Player.query.filter_by(judge=True).count(),
        matches_count=Match.query.count(),
    )
