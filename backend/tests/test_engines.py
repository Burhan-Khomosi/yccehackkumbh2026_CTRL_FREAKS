from app.services.allocation import allocate_students, AllocationError
from app.services.risk import evaluate_student
from app.services.scheduler import solve_schedule, find_conflicts
from app.services.repair import repair_entries

def test_allocation_capacity_and_department_isolation():
    students=[{"id":1,"department_id":1},{"id":2,"department_id":1},{"id":3,"department_id":2}]
    mentors=[{"id":10,"department_id":1,"capacity":2},{"id":20,"department_id":2,"capacity":1}]
    result=allocate_students(students,mentors)
    assert result=={1:10,2:10,3:20}
    with __import__("pytest").raises(AllocationError):
        allocate_students(students,mentors[:1])

def test_allocation_is_deterministic():
    s=[{"id":i,"department_id":1} for i in range(1,7)]
    m=[{"id":1,"department_id":1,"capacity":3},{"id":2,"department_id":1,"capacity":3}]
    assert allocate_students(s,m)==allocate_students(s,m)

def test_risk_exact_boundaries():
    assert evaluate_student(attendance_pct=75)["at_risk"] is False
    assert evaluate_student(attendance_pct=74)["flags"][0]["severity"] == "MED"
    assert evaluate_student(attendance_pct=74)["at_risk"] is False
    assert evaluate_student(attendance_pct=59)["at_risk"] is True
    assert evaluate_student(attendance_pct=90,previous_attendance_pct=90,current_attendance_pct=75)["flags"]==[]
    assert any(f["kind"]=="ATTENDANCE" for f in evaluate_student(attendance_pct=90,previous_attendance_pct=91,current_attendance_pct=75.9)["flags"])
    assert evaluate_student(internal_avg_pct=40)["flags"][0]["severity"]=="LOW"
    assert evaluate_student(internal_avg_pct=39.9)["flags"][0]["severity"]=="HIGH"
    assert evaluate_student(cgpa=7.5,previous_cgpa=8.0)["at_risk"] is False
    assert evaluate_student(cgpa=7.49,previous_cgpa=8.0)["at_risk"] is False
    assert evaluate_student(cgpa=7.7,previous_cgpa=8.0)["flags"][0]["severity"]=="LOW"
    assert evaluate_student(attendance_pct=74,cgpa=7.5,previous_cgpa=8.0)["at_risk"] is True
    assert evaluate_student(backlog_count=2)["at_risk"] is False
    assert evaluate_student(backlog_count=4)["risk_level"]=="HIGH"

def test_two_medium_flags_make_at_risk():
    result=evaluate_student(attendance_pct=70,internal_avg_pct=55,cgpa=8,previous_cgpa=8,backlog_count=2)
    assert result["at_risk"] is True

def test_scheduler_and_independent_checker():
    classes=[{"id":1,"course_id":1,"student_group":"G1","group_size":20,"department_id":1},
             {"id":2,"course_id":2,"student_group":"G1","group_size":20,"department_id":1},
             {"id":3,"course_id":3,"student_group":"G2","group_size":15,"department_id":1}]
    rooms=[{"id":1,"capacity":25},{"id":2,"capacity":30}]
    faculty=[{"id":1,"department_id":1},{"id":2,"department_id":1}]
    slots=[{"id":1},{"id":2},{"id":3}]
    result=solve_schedule(classes,rooms,slots,faculty)
    entries=[{"id":i,"room_id":a["room_id"],"faculty_id":a["faculty_id"],"timeslot_id":a["timeslot_id"],
              "student_group":a["student_group"],"group_size":a["group_size"]} for i,a in enumerate(result)]
    assert find_conflicts(entries,rooms)==[]

def test_scheduler_reports_infeasible():
    classes=[{"id":1,"student_group":"G","group_size":40,"department_id":1},
             {"id":2,"student_group":"G","group_size":40,"department_id":1}]
    with __import__("pytest").raises(ValueError):
        solve_schedule(classes,[{"id":1,"capacity":50}],[{"id":1}],[{"id":1,"department_id":1}])

def test_room_disruption_repair_preserves_unaffected():
    rooms=[{"id":1,"capacity":40},{"id":2,"capacity":40}]
    fac=[{"id":1,"department_id":1},{"id":2,"department_id":1}]
    slots=[{"id":1},{"id":2}]
    entries=[{"id":1,"course_id":1,"department_id":1,"room_id":1,"faculty_id":1,"timeslot_id":1,"student_group":"G1","group_size":20},
             {"id":2,"course_id":2,"department_id":1,"room_id":2,"faculty_id":2,"timeslot_id":1,"student_group":"G2","group_size":20}]
    result=repair_entries(entries,rooms,fac,slots,kind="ROOM",target_id=1,affected_slots=[1])
    assert result["conflict_count"]==0
    assert result["entries"][1]==entries[1]
    assert result["entries"][0]["room_id"]==2
