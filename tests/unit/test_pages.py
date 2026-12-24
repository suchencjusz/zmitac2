def test_home_and_matches_pages_render_with_empty_db(test_client):
    assert test_client.get("/").status_code == 200
    assert test_client.get("/match/all").status_code == 200
