#!/usr/bin/env python3
"""Mandatory standalone verifier for YCCE ED-04 ERP.

Runs against a live backend API server and checks:
1. Health check
2. Timetable generation & 0 hard-constraint conflicts (room, faculty, group, capacity)
3. Mentor allocation: all students assigned, 0 mentors over capacity
4. RBAC & data scoping across all 4 roles (STUDENT, MENTOR, HOD, ADMIN)
5. Risk accuracy vs backend/seed/ground_truth.json (precision and recall)
6. Live disruption repair drill (room outage -> 0 conflicts, unaffected entries preserved)

Usage:
    python verifier/verify.py --base-url http://localhost:8001
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEMO_PASSWORD = "Demo@12345"
DEMO_EMAILS = {
    "STUDENT": "student@demo.local",
    "MENTOR": "mentor@demo.local",
    "HOD": "hod@demo.local",
    "ADMIN": "admin@demo.local",
}


def request_json(
    base_url: str,
    method: str,
    path: str,
    token: str | None = None,
    body: dict | None = None,
) -> tuple[int, dict | list | str]:
    url = base_url.rstrip("/") + path
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = raw
        return exc.code, parsed


def login(base_url: str, email: str, password: str = DEMO_PASSWORD) -> tuple[str, dict]:
    status, data = request_json(base_url, "POST", "/api/v1/auth/login", body={"email": email, "password": password})
    if status != 200 or not isinstance(data, dict) or "access_token" not in data:
        raise RuntimeError(f"Login failed for {email}: HTTP {status} {data}")
    return data["access_token"], data["user"]


def find_local_conflicts(entries: list[dict]) -> list[str]:
    issues: list[str] = []
    seen_room: set[tuple[int, int]] = set()
    seen_fac: set[tuple[int, int]] = set()
    seen_grp: set[tuple[str, int]] = set()
    for e in entries:
        tid = e["timeslot_id"]
        rk = (e["room_id"], tid)
        fk = (e["faculty_id"], tid)
        gk = (e["student_group"], tid)
        if rk in seen_room:
            issues.append(f"Room {e['room_id']} clash at slot {tid}")
        seen_room.add(rk)
        if fk in seen_fac:
            issues.append(f"Faculty {e['faculty_id']} clash at slot {tid}")
        seen_fac.add(fk)
        if gk in seen_grp:
            issues.append(f"Group {e['student_group']} clash at slot {tid}")
        seen_grp.add(gk)
        if e["group_size"] > e["room_capacity"]:
            issues.append(f"Capacity violation on entry {e['id']}: {e['group_size']} > {e['room_capacity']}")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify live YCCE ED-04 backend against all hard rules.")
    parser.add_argument("--base-url", default="http://localhost:8001", help="Backend API base URL")
    parser.add_argument(
        "--ground-truth",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "backend" / "seed" / "ground_truth.json",
    )
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    results: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        results.append((name, ok, detail))

    # 0. Health check
    try:
        st, body = request_json(base, "GET", "/health")
        record("Health Check", st == 200 and body.get("database") == "up", f"HTTP {st}, db={body.get('database')}")
    except Exception as exc:
        record("Health Check", False, f"Unreachable: {exc}")
        _print_table(results)
        return 1

    # Log in all 4 roles
    tokens: dict[str, str] = {}
    users: dict[str, dict] = {}
    try:
        for role, email in DEMO_EMAILS.items():
            tokens[role], users[role] = login(base, email)
        record("Auth (4 Roles)", True, "Logged in STUDENT, MENTOR, HOD, ADMIN")
    except Exception as exc:
        record("Auth (4 Roles)", False, str(exc))
        _print_table(results)
        return 1

    adm_tok = tokens["ADMIN"]

    # 1. Mentor allocation & load check
    st, alloc = request_json(base, "POST", "/api/v1/mentors/allocate", token=adm_tok)
    st_loads, loads = request_json(base, "GET", "/api/v1/mentors/loads", token=adm_tok)
    st_all, all_students = request_json(base, "GET", "/api/v1/students", token=adm_tok)
    unassigned = [s["roll_no"] for s in all_students if s.get("mentor_id") is None] if st_all == 200 else ["?"]
    over_cap = [m["name"] for m in loads if m["load"] > m["capacity"]] if st_loads == 200 else ["?"]
    mentor_ok = st == 200 and not unassigned and not over_cap
    record(
        "Mentor Load Limits",
        mentor_ok,
        f"allocated={alloc.get('allocated')}, unassigned={len(unassigned)}, over_capacity={len(over_cap)}",
    )

    # 2. Timetable generation & independent conflict check
    st_gen, gen = request_json(base, "POST", "/api/v1/schedule/generate", token=adm_tok)
    st_tt, before_tt = request_json(base, "GET", "/api/v1/schedule", token=adm_tok)
    st_cf, cf = request_json(base, "GET", "/api/v1/schedule/conflicts", token=adm_tok)
    local_issues = find_local_conflicts(before_tt) if st_tt == 200 else ["Failed to fetch schedule"]
    tt_ok = st_gen == 200 and st_cf == 200 and cf.get("conflict_count") == 0 and not local_issues and len(before_tt) > 0
    record(
        "Timetable 0 Conflicts",
        tt_ok,
        f"entries={len(before_tt) if isinstance(before_tt, list) else 0}, api_conflicts={cf.get('conflict_count')}, local_issues={len(local_issues)}",
    )

    # 3. RBAC enforcement & data scoping across all 4 roles
    rbac_failures: list[str] = []
    # Forbidden matrix checks
    forbidden_calls = [
        ("STUDENT", "POST", "/api/v1/mentors/allocate"),
        ("STUDENT", "POST", "/api/v1/risk/recompute"),
        ("STUDENT", "POST", "/api/v1/schedule/generate"),
        ("STUDENT", "GET", "/api/v1/audit"),
        ("STUDENT", "GET", "/api/v1/escalations"),
        ("MENTOR", "POST", "/api/v1/mentors/allocate"),
        ("MENTOR", "POST", "/api/v1/risk/recompute"),
        ("MENTOR", "GET", "/api/v1/audit"),
        ("MENTOR", "GET", "/api/v1/dev/placements"),
        ("HOD", "POST", "/api/v1/mentors/allocate"),
        ("HOD", "POST", "/api/v1/schedule/generate"),
        ("HOD", "POST", "/api/v1/risk/recompute"),
    ]
    for role, method, path in forbidden_calls:
        code, _ = request_json(base, method, path, token=tokens[role])
        if code != 403:
            rbac_failures.append(f"{role} {method} {path} returned {code} (expected 403)")

    # Allowed + scoping checks
    _, stu_rows = request_json(base, "GET", "/api/v1/students", token=tokens["STUDENT"])
    if not isinstance(stu_rows, list) or len(stu_rows) != 1 or stu_rows[0]["id"] != users["STUDENT"]["student_id"]:
        rbac_failures.append("STUDENT /students scope leaked or empty")

    _, men_rows = request_json(base, "GET", "/api/v1/students", token=tokens["MENTOR"])
    men_fid = users["MENTOR"]["faculty_id"]
    if not isinstance(men_rows, list) or any(r["mentor_id"] != men_fid for r in men_rows):
        rbac_failures.append("MENTOR /students scope leaked non-mentees")

    _, hod_rows = request_json(base, "GET", "/api/v1/students", token=tokens["HOD"])
    hod_did = users["HOD"]["department_id"]
    if not isinstance(hod_rows, list) or any(r["department_id"] != hod_did for r in hod_rows):
        rbac_failures.append("HOD /students scope leaked other departments")

    record(
        "RBAC & Scoping",
        len(rbac_failures) == 0,
        "All 4 roles & scopes enforced" if not rbac_failures else "; ".join(rbac_failures[:3]),
    )

    # 4. Risk accuracy vs ground_truth.json
    st_rec, rec = request_json(base, "POST", "/api/v1/risk/recompute", token=adm_tok)
    st_ev, gt_eval = request_json(base, "GET", "/api/v1/judge/evaluate-ground-truth?cohort=seed", token=adm_tok)
    risk_ok = (
        st_rec == 200
        and st_ev == 200
        and gt_eval.get("precision") == 1.0
        and gt_eval.get("recall") == 1.0
    )
    record(
        "Risk Accuracy (Seed)",
        risk_ok,
        f"P={gt_eval.get('precision')}, R={gt_eval.get('recall')}, TP={gt_eval.get('tp')}, FP={gt_eval.get('fp')}, FN={gt_eval.get('fn')}",
    )

    # 5. Live disruption repair drill (Room outage -> 0 conflicts & unaffected preserved)
    if isinstance(before_tt, list) and before_tt:
        target = before_tt[0]
        st_dis, dis = request_json(
            base,
            "POST",
            "/api/v1/schedule/disruptions",
            token=adm_tok,
            body={
                "kind": "ROOM",
                "room_id": target["room_id"],
                "timeslot_ids": [target["timeslot_id"]],
                "note": "Verifier automated outage drill",
            },
        )
        _, after_tt = request_json(base, "GET", "/api/v1/schedule", token=adm_tok)
        after_issues = find_local_conflicts(after_tt)
        moved_ids = {m["entry_id"] for m in dis.get("moved", [])} if isinstance(dis, dict) else set()
        before_by_id = {e["id"]: e for e in before_tt}
        unaffected_intact = all(
            (e["room_id"], e["faculty_id"], e["timeslot_id"])
            == (before_by_id[e["id"]]["room_id"], before_by_id[e["id"]]["faculty_id"], before_by_id[e["id"]]["timeslot_id"])
            for e in after_tt
            if e["id"] not in moved_ids
        )
        dis_ok = st_dis == 200 and dis.get("conflict_count") == 0 and not after_issues and unaffected_intact and len(moved_ids) >= 1
        record(
            "Disruption Repair Drill",
            dis_ok,
            f"moved={len(moved_ids)}, conflicts={len(after_issues)}, unaffected_preserved={unaffected_intact}",
        )
    else:
        record("Disruption Repair Drill", False, "No schedule entries to test")

    _print_table(results)
    return 0 if all(ok for _, ok, _ in results) else 1


def _print_table(results: list[tuple[str, bool, str]]) -> None:
    print("\n=== YCCE ED-04 VERIFIER RESULTS ===")
    print(f"{'Check':<26} {'Status':<8} Detail")
    print("-" * 78)
    for name, ok, detail in results:
        print(f"{name:<26} {'PASS' if ok else 'FAIL':<8} {detail}")
    passed = sum(1 for _, ok, _ in results if ok)
    print("-" * 78)
    print(f"Summary: {passed}/{len(results)} checks passed\n")


if __name__ == "__main__":
    raise SystemExit(main())
