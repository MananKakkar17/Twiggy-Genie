def test_health_works_without_a_database(client, set_env):
    set_env(database_url="")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["db"] == "not_configured"


def test_health_reports_ok_with_a_database(client):
    assert client.get("/health").json()["db"] == "ok"


def test_health_reports_error_instead_of_crashing_when_db_is_unreachable(client, set_env):
    set_env(database_url="postgresql://nobody:nothing@127.0.0.1:1/none")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["db"] == "error"
    assert "nothing" not in response.text


def test_ping_never_touches_the_database(client, set_env):
    set_env(database_url="postgresql://nobody:nothing@127.0.0.1:1/none")
    response = client.get("/ping")
    assert response.status_code == 200 and response.json() == {"ok": True}


def test_monitors_that_use_head_get_a_success_answer(client):
    assert client.head("/ping").status_code == 200
    assert client.head("/health").status_code == 200
