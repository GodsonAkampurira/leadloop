from datetime import date, timedelta
import base64
from fastapi.testclient import TestClient
import main


def test_lead_lifecycle_and_dashboard(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "test_leadloop.db")
    with TestClient(main.app) as client:
        assert client.get("/api/health").status_code == 200
        follow_up = (date.today() - timedelta(days=1)).isoformat()
        response = client.post("/api/leads", json={
            "name": "Amina Example", "phone": "256700000001",
            "business": "Website design", "source": "WhatsApp",
            "value": 850000, "stage": "Quotation Sent",
            "next_follow_up": follow_up, "notes": "Asked for a revised quotation."
        })
        assert response.status_code == 201
        lead_id = response.json()["id"]
        dashboard = client.get("/api/dashboard").json()
        assert dashboard["total_leads"] == 1
        assert dashboard["active_leads"] == 1
        assert dashboard["pipeline_value"] == 850000
        assert dashboard["overdue_follow_ups"] == 1
        updated = client.patch(f"/api/leads/{lead_id}", json={"stage": "Won"})
        assert updated.status_code == 200
        assert updated.json()["stage"] == "Won"
        dashboard = client.get("/api/dashboard").json()
        assert dashboard["won_leads"] == 1
        assert dashboard["conversion_rate"] == 100
        assert dashboard["overdue_follow_ups"] == 0
        assert client.delete(f"/api/leads/{lead_id}").status_code == 200
        assert client.get("/api/leads").json() == []


def test_validation_rejects_invalid_stage_and_date(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "validation.db")
    with TestClient(main.app) as client:
        invalid_stage = client.post("/api/leads", json={
            "name": "Test Lead", "phone": "256700000002", "stage": "Maybe"
        })
        invalid_date = client.post("/api/leads", json={
            "name": "Test Lead", "phone": "256700000002", "next_follow_up": "tomorrow"
        })
        assert invalid_stage.status_code == 422
        assert invalid_date.status_code == 422


def test_missing_lead_returns_404(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "missing.db")
    with TestClient(main.app) as client:
        assert client.patch("/api/leads/999", json={"stage": "Won"}).status_code == 404
        assert client.delete("/api/leads/999").status_code == 404


def test_migrates_legacy_database(tmp_path, monkeypatch):
    import sqlite3
    database = tmp_path / "legacy.db"
    with sqlite3.connect(database) as connection:
        connection.execute("""CREATE TABLE leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL,
            business TEXT DEFAULT '', source TEXT DEFAULT 'WhatsApp', value REAL DEFAULT 0,
            stage TEXT DEFAULT 'New', next_follow_up TEXT DEFAULT '', notes TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        connection.execute("INSERT INTO leads (name, phone) VALUES (?, ?)",
                           ("Legacy Contact", "256700000003"))
    monkeypatch.setattr(main, "DB_PATH", database)
    main.init_db()
    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(leads)")}
        updated_at = connection.execute("SELECT updated_at FROM leads WHERE name = ?",
                                        ("Legacy Contact",)).fetchone()[0]
    assert "updated_at" in columns
    assert updated_at


def test_shared_pilot_password_protects_app_but_not_health(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "auth.db")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-secret-password")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "leadloop")
    with TestClient(main.app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/").status_code == 401
        token = base64.b64encode(b"leadloop:test-secret-password").decode("ascii")
        response = client.get("/", headers={"Authorization": "Basic " + token})
        assert response.status_code == 200
        assert "LeadLoop" in response.text