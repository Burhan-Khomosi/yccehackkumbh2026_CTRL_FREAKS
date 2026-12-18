import datetime as dt

import pytest

from app.db import get_engine
from seed.generate_seed import DEFAULT_DEMO_PASSWORD, run as run_seed


@pytest.fixture(scope="module")
def seeded_client():
    from fastapi.testclient import TestClient

    from app.main import app

    run_seed(get_engine(), ground_truth_path=None)
    with TestClient(app) as c:
        yield c


def _login(client, email: str, password: str = DEFAULT_DEMO_PASSWORD) -> tuple[dict, dict]:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    body = r.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def test_auth_rejects_bad_credentials_and_missing_token(seeded_client):
    assert seeded_client.get("/api/v1/auth/me").status_code == 401
    assert seeded_client.get("/api/v1/students").status_code == 401
    bad = seeded_client.post(
        "/api/v1/auth/login", json={"email": "admin@demo.local", "password": "wrong-password"}
    )
    assert bad.status_code == 401


def test_rbac_matrix_and_data_scoping(seeded_client):
    stu_hdr, stu_u = _login(seeded_client, "student@demo.local")
    men_hdr, men_u = _login(seeded_client, "mentor@demo.local")
    hod_hdr, hod_u = _login(seeded_client, "hod@demo.local")
    adm_hdr, _ = _login(seeded_client, "admin@demo.local")

    # /auth/me returns enriched identity
    me = seeded_client.get("/api/v1/auth/me", headers=stu_hdr).json()
    assert me["student_id"] == stu_u["student_id"]
    assert me["role"] == "STUDENT"

    # Student scoping: sees only own record
    stu_list = seeded_client.get("/api/v1/students", headers=stu_hdr).json()
    assert len(stu_list) == 1
    assert stu_list[0]["id"] == stu_u["student_id"]

    # Student cannot read another student
    other_id = 1 if stu_u["student_id"] != 1 else 2
    assert seeded_client.get(f"/api/v1/students/{other_id}", headers=stu_hdr).status_code == 403

    # Mentor scoping: sees only own mentees
    men_list = seeded_client.get("/api/v1/students", headers=men_hdr).json()
    assert len(men_list) > 0
    assert all(s["mentor_id"] == men_u["faculty_id"] for s in men_list)

    # HOD scoping: sees only own department
    hod_list = seeded_client.get("/api/v1/students", headers=hod_hdr).json()
    assert len(hod_list) == 76  # 4 semesters x 19 students in CSE
    assert all(s["department_id"] == hod_u["department_id"] for s in hod_list)

    # Admin sees all 304 students
    adm_list = seeded_client.get("/api/v1/students", headers=adm_hdr).json()
    assert len(adm_list) == 304

    # Forbidden admin/engine endpoints for non-admin
    for hdr in (stu_hdr, men_hdr, hod_hdr):
        assert seeded_client.post("/api/v1/mentors/allocate", headers=hdr).status_code == 403
        assert seeded_client.post("/api/v1/risk/recompute", headers=hdr).status_code == 403
        assert seeded_client.post("/api/v1/schedule/generate", headers=hdr).status_code == 403
        assert seeded_client.get("/api/v1/judge/overview", headers=hdr).status_code == 403

    # Placement records RBAC: Mentor forbidden (403), Student own, HOD dept, Admin all
    assert seeded_client.get("/api/v1/dev/placements", headers=men_hdr).status_code == 403
    assert seeded_client.get("/api/v1/dev/placements", headers=stu_hdr).status_code == 200
    assert seeded_client.get("/api/v1/dev/placements", headers=hod_hdr).status_code == 200
    assert seeded_client.get("/api/v1/dev/placements", headers=adm_hdr).status_code == 200

    # Audit log RBAC: Student & Mentor 403, HOD & Admin 200
    assert seeded_client.get("/api/v1/audit", headers=stu_hdr).status_code == 403
    assert seeded_client.get("/api/v1/audit", headers=men_hdr).status_code == 403
    assert seeded_client.get("/api/v1/audit", headers=hod_hdr).status_code == 200
    assert seeded_client.get("/api/v1/audit", headers=adm_hdr).status_code == 200


def test_engines_and_workflows_end_to_end(seeded_client):
    stu_hdr, stu_u = _login(seeded_client, "student@demo.local")
    men_hdr, men_u = _login(seeded_client, "mentor@demo.local")
    hod_hdr, _ = _login(seeded_client, "hod@demo.local")
    adm_hdr, _ = _login(seeded_client, "admin@demo.local")

    # 1. Recompute risk flags & verify 100% accuracy vs ground truth
    r_risk = seeded_client.post("/api/v1/risk/recompute", headers=adm_hdr)
    assert r_risk.status_code == 200
    assert r_risk.json()["students_scanned"] == 304
    assert r_risk.json()["at_risk_students"] == 48

    gt_eval = seeded_client.get("/api/v1/judge/evaluate-ground-truth?cohort=seed", headers=adm_hdr).json()
    assert gt_eval["precision"] == 1.0
    assert gt_eval["recall"] == 1.0
    assert gt_eval["mismatches"] == []

    # 2. Allocate mentors & check 0 capacity violations
    r_alloc = seeded_client.post("/api/v1/mentors/allocate", headers=adm_hdr)
    assert r_alloc.status_code == 200
    assert r_alloc.json()["allocated"] == 304
    loads = seeded_client.get("/api/v1/mentors/loads", headers=adm_hdr).json()
    assert all(m["load"] <= m["capacity"] for m in loads)

    # 3. Generate conflict-free timetable & verify per-role schedule views
    r_gen = seeded_client.post("/api/v1/schedule/generate", headers=adm_hdr)
    assert r_gen.status_code == 200, r_gen.text
    assert r_gen.json()["scheduled"] == 80
    assert r_gen.json()["conflict_count"] == 0

    conflicts = seeded_client.get("/api/v1/schedule/conflicts", headers=adm_hdr).json()
    assert conflicts["conflict_count"] == 0

    adm_tt = seeded_client.get("/api/v1/schedule", headers=adm_hdr).json()
    assert len(adm_tt) == 80
    stu_tt = seeded_client.get("/api/v1/schedule", headers=stu_hdr).json()
    assert len(stu_tt) == 5

    # 4. Trigger room disruption & verify repair preserves unaffected entries and keeps 0 conflicts
    target = adm_tt[0]
    r_dis = seeded_client.post(
        "/api/v1/schedule/disruptions",
        headers=adm_hdr,
        json={
            "kind": "ROOM",
            "room_id": target["room_id"],
            "timeslot_ids": [target["timeslot_id"]],
            "note": "Projector repair test",
        },
    )
    assert r_dis.status_code == 200, r_dis.text
    dis_body = r_dis.json()
    assert dis_body["conflict_count"] == 0
    assert len(dis_body["moved"]) >= 1
    assert seeded_client.get("/api/v1/schedule/conflicts", headers=adm_hdr).json()["conflict_count"] == 0

    # 5. Mentoring: meeting, action plan, escalation Mentor -> HOD -> Admin
    # Refresh demo student's current mentor after reallocation
    stu_detail = seeded_client.get(f"/api/v1/students/{stu_u['student_id']}", headers=adm_hdr).json()
    mentee_id = stu_u["student_id"]
    # Find a mentee belonging to demo mentor
    mentees = seeded_client.get(f"/api/v1/mentors/{men_u['faculty_id']}/mentees", headers=men_hdr).json()
    target_mentee_id = mentees[0]["id"]

    m_resp = seeded_client.post(
        "/api/v1/meetings",
        headers=men_hdr,
        json={
            "student_id": target_mentee_id,
            "date": dt.date.today().isoformat(),
            "notes": "Weekly mentoring check-in",
            "action_items": ["Complete lab submissions"],
        },
    )
    assert m_resp.status_code == 200

    ap_resp = seeded_client.post(
        "/api/v1/action-plans",
        headers=men_hdr,
        json={"student_id": target_mentee_id, "text": "Attend next 10 lectures"},
    )
    assert ap_resp.status_code == 200
    ap_id = ap_resp.json()["id"]
    assert (
        seeded_client.patch(f"/api/v1/action-plans/{ap_id}", headers=men_hdr, json={"status": "IN_PROGRESS"})
        .status_code
        == 200
    )
    assert len(seeded_client.get("/api/v1/action-plans", headers=men_hdr).json()) >= 1

    esc_resp = seeded_client.post(
        "/api/v1/escalations",
        headers=men_hdr,
        json={"student_id": target_mentee_id, "reason": "Repeated absence despite warning"},
    )
    assert esc_resp.status_code == 200
    esc_id = esc_resp.json()["id"]
    assert (
        seeded_client.patch(
            f"/api/v1/escalations/{esc_id}", headers=hod_hdr, json={"status": "ACKNOWLEDGED"}
        ).status_code
        == 200
    )

    # 6. Holistic development CRUD & placement readiness
    assert (
        seeded_client.post(
            "/api/v1/dev/skills", headers=stu_hdr, json={"name": "FastAPI", "level": "ADVANCED"}
        ).status_code
        == 200
    )
    assert (
        seeded_client.post(
            "/api/v1/dev/projects",
            headers=stu_hdr,
            json={"title": "Campus Timetable Solver", "description": "Constraint solver"},
        ).status_code
        == 200
    )
    readiness = seeded_client.get(
        f"/api/v1/dev/placement-readiness/{mentee_id}", headers=stu_hdr
    ).json()
    assert readiness["score"] >= 0

    # 7. Requests & Grievances
    req_r = seeded_client.post(
        "/api/v1/requests", headers=stu_hdr, json={"type": "BONAFIDE", "details": "Bank account"}
    )
    assert req_r.status_code == 200
    req_id = req_r.json()["id"]
    assert (
        seeded_client.patch(
            f"/api/v1/requests/{req_id}/decision", headers=hod_hdr, json={"status": "APPROVED"}
        ).status_code
        == 200
    )

    grv_r = seeded_client.post(
        "/api/v1/grievances",
        headers=stu_hdr,
        json={"category": "FACILITIES", "text": "Lab workstation monitor flickering"},
    )
    assert grv_r.status_code == 200
    assert seeded_client.get("/api/v1/grievances/sla", headers=hod_hdr).status_code == 200

    # 8. Reports (CSV & PDF)
    for fmt, ctype in (("csv", "text/csv"), ("pdf", "application/pdf")):
        for name in ("students", "risk"):
            rep = seeded_client.get(f"/api/v1/reports/{name}.{fmt}", headers=hod_hdr)
            assert rep.status_code == 200
            assert ctype in rep.headers["content-type"]
            assert len(rep.content) > 20

    # 9. Judge live cohort injection + risk recompute + accuracy check
    inj = seeded_client.post("/api/v1/judge/inject-cohort", headers=adm_hdr, json={"count": 15, "tag": "TST"})
    assert inj.status_code == 200
    assert seeded_client.post("/api/v1/risk/recompute", headers=adm_hdr).status_code == 200
    inj_eval = seeded_client.get("/api/v1/judge/evaluate-ground-truth?cohort=injected", headers=adm_hdr).json()
    assert inj_eval["precision"] == 1.0
    assert inj_eval["recall"] == 1.0
