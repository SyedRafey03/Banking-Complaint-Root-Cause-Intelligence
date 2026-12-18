"""End-to-end API integration tests including Employee ID auth, personal portals, and CSV analysis."""

from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.config import settings
from backend.app.main import app


@pytest.fixture()
def client(tmp_path: Path):
    test_db = tmp_path / "test_banking.db"
    original_engine = settings.db_engine
    original_db = settings.database_path
    settings.db_engine = "sqlite"
    settings.database_path = test_db
    try:
        with TestClient(app) as c:
            yield c
    finally:
        settings.db_engine = original_engine
        settings.database_path = original_db


def _signup_and_login(client: TestClient, employee_id: str, password: str = "StrongPassword123") -> dict[str, str]:
    res = client.post(
        "/api/auth/signup",
        json={
            "employee_id": employee_id,
            "full_name": f"Employee {employee_id}",
            "email": f"{employee_id.lower()}@bank.com",
            "role": "Operations & Risk Manager",
            "password": password,
        },
    )
    assert res.status_code == 201
    login_res = client.post(
        "/api/auth/login",
        json={"identifier": employee_id, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_employee_id_whitelist_and_single_signup_rule(client: TestClient) -> None:
    assert client.get("/api/dashboard").status_code == 401

    bad_emp = client.post(
        "/api/auth/signup",
        json={
            "employee_id": "23281A9999",
            "full_name": "Unauthorized User",
            "email": "unauth@bank.com",
            "role": "Operations & Risk Manager",
            "password": "StrongPassword123",
        },
    )
    assert bad_emp.status_code == 403

    first = client.post(
        "/api/auth/signup",
        json={
            "employee_id": "23281a05b0",
            "full_name": "Approved Employee",
            "email": "emp.b0@bank.com",
            "role": "Operations & Risk Manager",
            "password": "StrongPassword123",
        },
    )
    assert first.status_code == 201
    assert first.json()["user"]["employee_id"] == "23281A05B0"

    dup = client.post(
        "/api/auth/signup",
        json={
            "employee_id": "23281A05B0",
            "full_name": "Duplicate Attempt",
            "email": "other@bank.com",
            "role": "Operations & Risk Manager",
            "password": "StrongPassword123",
        },
    )
    assert dup.status_code == 409

    # Login by Employee ID works
    login_id = client.post(
        "/api/auth/login",
        json={"identifier": "23281A05B0", "password": "StrongPassword123"},
    )
    assert login_id.status_code == 200
    headers = {"Authorization": f"Bearer {login_id.json()['token']}"}

    # Email-only login is rejected (Employee ID required)
    login_email = client.post(
        "/api/auth/login",
        json={"identifier": "emp.b0@bank.com", "password": "StrongPassword123"},
    )
    assert login_email.status_code == 401

    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["user"]["employee_id"] == "23281A05B0"

    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/dashboard", headers=headers).status_code == 401


def test_per_user_portal_isolation_and_saved_progress(client: TestClient) -> None:
    # Fresh employee starts with 0 complaints (clean personal portal)
    hdr_a = _signup_and_login(client, "23281A0581", "PassA123!")
    dash_a0 = client.get("/api/dashboard", headers=hdr_a)
    assert dash_a0.status_code == 200
    assert dash_a0.json()["kpis"]["total_complaints"] == 0

    # Manual single complaint submission works (including concise 8+ char text)
    single_res = client.post(
        "/api/complaints",
        headers=hdr_a,
        json={
            "channel": "ATM",
            "product_line": "Checking & Savings",
            "region": "West",
            "customer_segment": "Retail",
            "raw_text": "ATM failed to dispense cash",
        },
    )
    assert single_res.status_code == 201
    assert single_res.json()["complaint"]["raw_text"] == "ATM failed to dispense cash"

    # Employee A uploads CSV, clusters, and updates an action to 'In Progress'
    csv_rows = [
        "channel,product_line,region,customer_segment,raw_text",
        "Mobile App,Digital Banking,West,Retail,\"Mobile check deposit failed with ERR-409 on v4.8.2 and placed a 7-day hold on ₹12,000 check.\"",
        "Mobile App,Digital Banking,West,Retail,\"Remote check deposit on mobile app v4.8.2 gave ERR-409 duplicate hold for ₹9,000 payroll check.\"",
        "ATM,Checking & Savings,Northeast,Retail,\"ATM timed out with ISO-91 and dispensed zero cash for ₹3,000 withdrawal.\"",
        "ATM,Checking & Savings,Northeast,Retail,\"ATM cash dispenser jammed with ISO-91 timeout and debited ₹4,000 without cash.\"",
    ]
    up_res = client.post(
        "/api/complaints/upload",
        headers=hdr_a,
        files={"file": ("emp_a.csv", "\n".join(csv_rows).encode("utf-8"), "text/csv")},
        data={"recluster": "true", "mode": "replace"},
    )
    assert up_res.status_code == 200
    assert up_res.json()["ingestion"]["inserted_count"] == 4
    assert up_res.json()["pipeline"]["clusters_discovered"] >= 2

    actions_a = client.get("/api/actions", headers=hdr_a).json()["items"]
    assert len(actions_a) >= 2
    target_action_id = actions_a[0]["id"]
    client.patch(
        f"/api/actions/{target_action_id}",
        headers=hdr_a,
        json={"status": "In Progress"},
    )

    # Employee A logs out
    client.post("/api/auth/logout", headers=hdr_a)

    # Employee B logs in -> must see their own empty portal (0 complaints, 0 actions)
    hdr_b = _signup_and_login(client, "23281A05C0", "PassB123!")
    assert client.get("/api/dashboard", headers=hdr_b).json()["kpis"]["total_complaints"] == 0
    assert len(client.get("/api/actions", headers=hdr_b).json()["items"]) == 0

    # Employee A logs back in -> resumes right where they left off!
    relogin = client.post(
        "/api/auth/login",
        json={"identifier": "23281A0581", "password": "PassA123!"},
    )
    assert relogin.status_code == 200
    hdr_a2 = {"Authorization": f"Bearer {relogin.json()['token']}"}
    assert client.get("/api/dashboard", headers=hdr_a2).json()["kpis"]["total_complaints"] == 4
    saved_actions = client.get("/api/actions", headers=hdr_a2).json()["items"]
    assert any(a["id"] == target_action_id and a["status"] == "In Progress" for a in saved_actions)


def test_csv_upload_cluster_rca_and_delete(client: TestClient) -> None:
    hdr = _signup_and_login(client, "23281A05B9")
    csv_rows = [
        "channel,product_line,region,customer_segment,raw_text",
        "Mobile App,Digital Banking,West,Retail,\"Mobile check deposit failed with ERR-409 on v4.8.2 and placed a 7-day hold on ₹12,000 check.\"",
        "Mobile App,Digital Banking,Midwest,SMB,\"Remote check deposit on mobile app v4.8.2 gave ERR-409 duplicate hold for ₹9,000 cheque.\"",
        "Mobile App,Digital Banking,West,Retail,\"Mobile RDC check deposit rejected with ERR-409 and locked ₹15,000 funds.\"",
        "ATM,Checking & Savings,Northeast,Retail,\"ATM timed out with ISO-91 and dispensed zero cash for ₹3,000 withdrawal.\"",
        "ATM,Checking & Savings,Northeast,Retail,\"ATM cash dispenser jammed with ISO-91 timeout and debited ₹4,000 without cash.\"",
        "ATM,Checking & Savings,Midwest,Retail,\"Branch ATM terminal timed out (ISO-91) and failed to dispense ₹2,000 cash.\"",
    ]
    up_res = client.post(
        "/api/complaints/upload",
        headers=hdr,
        files={"file": ("batch.csv", "\n".join(csv_rows).encode("utf-8"), "text/csv")},
        data={"recluster": "true", "mode": "replace"},
    )
    assert up_res.status_code == 200
    assert up_res.json()["ingestion"]["inserted_count"] == 6

    clusters = client.get("/api/clusters", headers=hdr).json()["items"]
    assert len(clusters) >= 2
    first_id = clusters[0]["id"]

    detail = client.get(f"/api/clusters/{first_id}", headers=hdr).json()
    assert detail["root_cause"] is not None
    assert len(detail["actions"]) >= 1

    inv = client.post(f"/api/clusters/{first_id}/investigate", headers=hdr)
    assert inv.status_code == 200

    # Mark cluster as Monitoring -> its corrective actions automatically become In Progress
    mon_res = client.patch(
        f"/api/clusters/{first_id}/status",
        headers=hdr,
        json={"status": "Monitoring"},
    )
    assert mon_res.status_code == 200
    mon_actions = client.get("/api/actions", headers=hdr, params={"cluster_id": first_id}).json()["items"]
    assert len(mon_actions) >= 1
    assert all(a["status"] == "In Progress" for a in mon_actions)

    # Mark cluster as Solved -> its corrective actions automatically become Solved & dashboard updates
    solved_res = client.patch(
        f"/api/clusters/{first_id}/status",
        headers=hdr,
        json={"status": "Solved"},
    )
    assert solved_res.status_code == 200
    assert solved_res.json()["cluster"]["status"] == "Solved"
    solved_actions = client.get("/api/actions", headers=hdr, params={"cluster_id": first_id}).json()["items"]
    assert len(solved_actions) >= 1
    assert all(a["status"] == "Solved" for a in solved_actions)
    dash_full = client.get("/api/dashboard", headers=hdr).json()
    dash_solved = dash_full["kpis"]
    assert dash_solved["solved_clusters"] == 1
    assert dash_solved["solved_complaints"] == clusters[0]["complaint_count"]
    assert any(
        c["id"] == first_id and c["status"] == "Solved"
        for c in dash_full["top_clusters"]
    )

    # Reverse sync: updating second cluster's corrective action -> updates cluster & dashboard
    second_id = clusters[1]["id"]
    second_actions = client.get("/api/actions", headers=hdr, params={"cluster_id": second_id}).json()["items"]
    assert len(second_actions) >= 1
    second_action_id = second_actions[0]["id"]

    act_prog = client.patch(
        f"/api/actions/{second_action_id}",
        headers=hdr,
        json={"status": "In Progress"},
    )
    assert act_prog.status_code == 200
    assert client.get(f"/api/clusters/{second_id}", headers=hdr).json()["cluster"]["status"] == "Monitoring"

    act_appr = client.patch(
        f"/api/actions/{second_action_id}",
        headers=hdr,
        json={"status": "Solved"},
    )
    assert act_appr.status_code == 200
    assert client.get(f"/api/clusters/{second_id}", headers=hdr).json()["cluster"]["status"] == "Solved"
    assert client.get("/api/dashboard", headers=hdr).json()["kpis"]["solved_clusters"] == 2

    # Single delete removes one complaint, Delete All clears remaining complaints
    all_cmp = client.get("/api/complaints", headers=hdr).json()["items"]
    first_cmp_id = all_cmp[0]["id"]
    del_one = client.delete(f"/api/complaints/{first_cmp_id}", headers=hdr)
    assert del_one.status_code == 200
    assert del_one.json()["deleted"] is True

    del_all = client.delete("/api/complaints", headers=hdr)
    assert del_all.status_code == 200
    assert del_all.json()["deleted_count"] == 5
    assert client.get("/api/dashboard", headers=hdr).json()["kpis"]["total_complaints"] == 0


def test_profile_update_name_avatar_and_theme(client: TestClient) -> None:
    hdr = _signup_and_login(client, "23281A0581", "PassProfile123!")
    sample_png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="

    # Reject unsupported avatar formats
    bad_avatar = client.patch(
        "/api/auth/profile",
        headers=hdr,
        json={"avatar_data": "not-an-image"},
    )
    assert bad_avatar.status_code == 400

    # Update employee name, profile picture, and dark theme in SQL
    upd = client.patch(
        "/api/auth/profile",
        headers=hdr,
        json={
            "full_name": "Syed Abdul Rafey",
            "avatar_data": sample_png,
            "theme_mode": "dark",
        },
    )
    assert upd.status_code == 200
    user = upd.json()["user"]
    assert user["full_name"] == "Syed Abdul Rafey"
    assert user["avatar_data"] == sample_png
    assert user["theme_mode"] == "dark"

    # Verify /api/auth/me persists the updates
    me = client.get("/api/auth/me", headers=hdr).json()["user"]
    assert me["full_name"] == "Syed Abdul Rafey"
    assert me["avatar_data"] == sample_png
    assert me["theme_mode"] == "dark"

    # Clear profile picture cleanly
    cleared = client.patch(
        "/api/auth/profile",
        headers=hdr,
        json={"clear_avatar": True, "theme_mode": "light"},
    )
    assert cleared.status_code == 200
    assert cleared.json()["user"]["avatar_data"] is None
    assert cleared.json()["user"]["theme_mode"] == "light"
