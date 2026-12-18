"""Deterministic, capacity-safe mentor allocation."""
from collections import defaultdict

class AllocationError(ValueError):
    def __init__(self, unallocated):
        self.unallocated = list(unallocated)
        super().__init__(f"Insufficient mentor capacity; unallocated students: {', '.join(map(str, self.unallocated))}")

def allocate_students(students, mentors, risk_ids=None):
    """Return {student_id: mentor_id}; input rows are dict-like with id/department_id/capacity.

    Uses department-local least-loaded round robin. Risk IDs are spread by stable sorting,
    never used to bypass department or capacity constraints.
    """
    risk_ids = set(risk_ids or ())
    mentor_rows = sorted(mentors, key=lambda m: (m["department_id"], m["id"]))
    student_rows = sorted(students, key=lambda s: (s["department_id"], s["id"] not in risk_ids, s["id"]))
    by_dept = defaultdict(list)
    for m in mentor_rows:
        cap = int(m.get("capacity", 0))
        if cap < 0:
            raise ValueError("Mentor capacity cannot be negative")
        by_dept[m["department_id"]].append({"id": m["id"], "capacity": cap, "load": int(m.get("load", 0))})
    result, unallocated = {}, []
    for s in student_rows:
        candidates = [m for m in by_dept[s["department_id"]] if m["load"] < m["capacity"]]
        if not candidates:
            unallocated.append(s["id"])
            continue
        chosen = min(candidates, key=lambda m: (m["load"], m["id"]))
        result[s["id"]] = chosen["id"]
        chosen["load"] += 1
    if unallocated:
        raise AllocationError(unallocated)
    return result
