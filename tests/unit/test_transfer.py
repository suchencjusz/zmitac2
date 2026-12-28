import io
import json
from datetime import datetime, timedelta

import pytest
from extensions import db
from models.models import GameMode, Match, MatchPlayer, Player
from services.match_service import MatchService


@pytest.fixture
def admin(test_client):
    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    return test_client


def upload(client, data):
    content = data if isinstance(data, bytes) else json.dumps(data).encode()
    file = {"file": (io.BytesIO(content), "mecze.json")}
    return client.post("/admin/import_matches", data=file, follow_redirects=True).get_data(as_text=True)


def match(**changes):
    base = {"date": "2026-01-01T12:00:00", "is_ranked": True, "game_mode": "8-ball", "additional_info": None}
    return base | {"judge": "admin", "winners": ["ala"], "losers": ["ola"]} | changes


def file_with(*matches):
    return {"format": "zmitac2", "version": 1, "matches": list(matches)}


def elos():
    return {p.nick: round(p.elo, 6) for p in Player.query if p.nick != "admin"}


def test_export_and_import_keep_everything(admin):
    a, b, c, d = players = [Player(nick=n, password="tajny-hash", info="tajne-info") for n in ("ala", "ola", "ż/ó", "sędzia")]
    mode = GameMode(name="9-ball")
    db.session.add_all([*players, mode])
    db.session.commit()

    def add(date, winners, losers, **fields):
        m = Match(date=date, creator_id=d.id, **{"game_mode_id": 1, "is_ranked": True} | fields)
        m.players = [MatchPlayer(player_id=p.id, is_winner=True, elo_change=0) for p in winners]
        m.players += [MatchPlayer(player_id=p.id, is_winner=False, elo_change=0) for p in losers]
        db.session.add(m)
        db.session.commit()

    add(datetime(2026, 1, 2, 18, 30, 15, 123), [a], [b], additional_info="o piwo,\n\"dwa\"")
    add(datetime(2026, 1, 1, 18, 30), [b, c], [a, d], game_mode_id=mode.id)
    add(datetime(2026, 1, 3), [b], [a], is_ranked=False)
    MatchService.recalculate_elo(db.session)
    db.session.commit()
    elo_before = elos()

    response = admin.get("/admin/export_zmitac2")
    exported = response.get_json()
    assert "tajn" not in response.get_data(as_text=True)
    assert exported["matches"][0]["judge"] == "sędzia"

    admin.post("/admin/clear_db", data={"password": "admin123"})
    admin.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    db.session.expunge_all()
    assert Match.query.count() == 0

    assert "Zaimportowano 3" in upload(admin, response.data)
    assert admin.get("/admin/export_zmitac2").get_json() == exported
    assert elos() == elo_before
    judge = Player.query.filter_by(nick="sędzia").one()
    assert not judge.judge and not judge.admin


@pytest.mark.parametrize(
    "broken",
    [
        match(winners=[]),
        match(losers=["ola", "ela"]),
        match(losers=["ala"]),
        match(losers=[""]),
        match(losers=["x" * 65]),
        match(judge=None),
        match(date="wczoraj"),
        match(date="2026-01-01T12:00:00+01:00"),
        match(date=(datetime.now() + timedelta(days=1)).isoformat()),
        "glupoty",
    ],
)
def test_one_broken_match_stops_the_whole_import(admin, broken):
    page = upload(admin, file_with(match(), broken))

    assert "Nic nie zaimportowano" in page
    assert "meczu nr 2" in page
    assert Match.query.count() == 0
    assert Player.query.count() == 1


@pytest.mark.parametrize("data", [b"to nie json", b"\xff\xfe\x00", [], {"matches": []}, {"format": "zmitac2", "version": 2}])
def test_other_files_are_rejected(admin, data):
    assert "Nic nie zaimportowano" in upload(admin, data)


def test_import_only_without_existing_matches(admin):
    upload(admin, file_with(match()))

    assert "tylko do pustej bazy" in upload(admin, file_with(match()))
    assert Match.query.count() == 1


def test_only_admin_can_export(test_client):
    assert test_client.get("/admin/export_zmitac2").status_code == 302


def test_admin_menu_has_categories(admin):
    page = admin.get("/info/actions").get_data(as_text=True)

    assert all(f"<h2>{name}</h2>" in page for name in ("Gracze", "Mecze", "Dane", "Konto"))
    assert "/admin/export_zmitac2" in page
