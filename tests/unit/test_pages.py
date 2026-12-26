def test_home_and_matches_pages_render_with_empty_db(test_client):
    assert test_client.get("/").status_code == 200
    assert test_client.get("/match/all").status_code == 200


def test_exported_matches_can_be_imported_back(app, test_client):
    import io

    from models.models import Match

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    csv_data = (
        "id,a,b,winner,date,multi_game\n"
        "2,\"['b', 'c']\",\"['d', 'e']\",b,2025-07-02 13:07:00,True\n"
        "1,['a'],['b'],a,2025-07-02 13:00:00,False\n"
    )
    test_client.post("/admin/import_matches", data={"file": (io.BytesIO(csv_data.encode()), "m.csv")})

    exported = test_client.get("/admin/export_matches")
    assert exported.status_code == 200

    lines = exported.get_data(as_text=True).splitlines()
    assert lines[0] == "id,a,b,winner,date,multi_game"
    assert len(lines) == 3
    assert "2025-07-02 13:07:00" in lines[1]  # najnowszy pierwszy

    with app.app_context():
        from extensions import db

        db.session.query(Match).delete()
        db.session.commit()



def test_clear_db_keeps_admin_and_default_game_mode(app, test_client):
    from models.models import GameMode, Player

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    test_client.post("/admin/clear_db")

    with app.app_context():
        assert Player.query.filter_by(nick="admin").first() is not None
        assert GameMode.query.filter_by(name="8-ball").first() is not None


def test_snow_season_dates():
    from datetime import datetime

    from main import is_snow_season

    assert not is_snow_season(datetime(2026, 12, 5, 23, 59))
    assert is_snow_season(datetime(2026, 12, 6))
    assert is_snow_season(datetime(2026, 12, 31, 23, 59))
    assert not is_snow_season(datetime(2027, 1, 1))
    assert not is_snow_season(datetime(2026, 6, 6))
