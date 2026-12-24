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

