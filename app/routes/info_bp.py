from crud.stats import get_match_dates, get_rivals
from extensions import get_db
from flask import Blueprint, render_template
from flask_login import login_required
from flask_wtf.csrf import CSRFProtect
from utils.chart import heatmap_chart, months_chart, relations_chart

csrf = CSRFProtect()


info_bp = Blueprint("info", __name__)


@info_bp.route("/actions", methods=["GET"])
@login_required
def actions():
    return render_template("info/actions.html")


@info_bp.route("/about", methods=["GET"])
def about():
    return render_template("info/about.html")


@info_bp.route("/rules", methods=["GET"])
def rules():
    return render_template("info/rules.html")


@info_bp.route("/stats", methods=["GET"])
def stats():
    dates = get_match_dates(get_db())
    rivals = get_rivals(get_db())

    return render_template(
        "info/stats.html",
        total=len(dates),
        heatmap=heatmap_chart(dates) if dates else None,
        months=months_chart(dates) if dates else None,
        relations=relations_chart(tuple(rivals)) if rivals else None,
        rivals=rivals,
    )
