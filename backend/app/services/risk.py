"""Rule-based risk evaluation. No probabilistic or LLM decisions are used."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    attendance_min: float = 75.0
    attendance_drop_points: float = 15.0
    marks_drop_percent: float = 20.0
    marks_min_percent: float = 40.0
    cgpa_drop: float = 0.5
    backlog_min: int = 2

    @classmethod
    def from_config(cls) -> "Thresholds":
        from app.config import get_settings

        s = get_settings()
        return cls(
            attendance_min=s.risk_attendance_min,
            attendance_drop_points=s.risk_attendance_drop_points,
            marks_drop_percent=s.risk_marks_drop_percent,
            marks_min_percent=s.risk_marks_min_percent,
            cgpa_drop=s.risk_cgpa_drop,
            backlog_min=s.risk_backlog_min,
        )

def evaluate_student(*, attendance_pct=None, previous_attendance_pct=None, current_attendance_pct=None,
                     internal_avg_pct=None, previous_internal_avg_pct=None,
                     cgpa=None, previous_cgpa=None, backlog_count=0,
                     thresholds=Thresholds()):
    flags = []
    if attendance_pct is not None:
        if attendance_pct < 60:
            flags.append({"kind":"ATTENDANCE","severity":"HIGH",
                          "reason":f"Attendance {attendance_pct:.1f}% is critically low (below 60%)"})
        elif attendance_pct < thresholds.attendance_min:
            flags.append({"kind":"ATTENDANCE","severity":"MED",
                          "reason":f"Attendance {attendance_pct:.1f}% is below {thresholds.attendance_min:.0f}%"})
        elif attendance_pct < 80:
            flags.append({"kind":"ATTENDANCE","severity":"LOW",
                          "reason":f"Attendance {attendance_pct:.1f}% is approaching the 75% threshold"})
        recent = current_attendance_pct if current_attendance_pct is not None else attendance_pct
        if previous_attendance_pct is not None:
            att_drop = round(float(previous_attendance_pct) - float(recent), 6)
            if att_drop > thresholds.attendance_drop_points:
                flags.append({"kind":"ATTENDANCE","severity":"HIGH",
                              "reason":f"Attendance dropped by {att_drop:.1f} percentage points between periods"})
    if internal_avg_pct is not None:
        if internal_avg_pct < thresholds.marks_min_percent:
            flags.append({"kind":"MARKS","severity":"HIGH",
                          "reason":f"Internal average {internal_avg_pct:.1f}% is below {thresholds.marks_min_percent:.0f}%"})
        elif internal_avg_pct < 45:
            flags.append({"kind":"MARKS","severity":"LOW",
                          "reason":f"Internal average {internal_avg_pct:.1f}% is close to the 40% threshold"})
        if previous_internal_avg_pct is not None and previous_internal_avg_pct > 0:
            drop = round((float(previous_internal_avg_pct) - float(internal_avg_pct)) / float(previous_internal_avg_pct) * 100, 6)
            if drop > thresholds.marks_drop_percent:
                flags.append({"kind":"MARKS","severity":"MED",
                              "reason":f"Internal average dropped by {drop:.1f}% versus previous term"})
    if cgpa is not None and previous_cgpa is not None:
        dip = round(float(previous_cgpa) - float(cgpa), 6)
        if dip >= thresholds.cgpa_drop:
            flags.append({"kind":"CGPA","severity":"MED",
                          "reason":f"CGPA declined by {dip:.2f} points"})
        elif dip >= 0.3:
            flags.append({"kind":"CGPA","severity":"LOW",
                          "reason":f"CGPA declined by {dip:.2f} points"})
    if int(backlog_count or 0) >= 4:
        flags.append({"kind":"BACKLOG","severity":"HIGH",
                      "reason":f"{int(backlog_count)} active backlogs"})
    elif int(backlog_count or 0) >= thresholds.backlog_min:
        flags.append({"kind":"BACKLOG","severity":"MED",
                      "reason":f"{int(backlog_count)} active backlogs"})
    elif int(backlog_count or 0) == 1:
        flags.append({"kind":"BACKLOG","severity":"LOW",
                      "reason":"1 active backlog"})
    # A student has one active flag per kind. If multiple rules for a kind fire,
    # preserve the strongest severity and combine their explanations.
    order = {"LOW": 1, "MED": 2, "HIGH": 3}
    merged = {}
    for flag in flags:
        current = merged.get(flag["kind"])
        if current is None:
            merged[flag["kind"]] = dict(flag)
        else:
            if order[flag["severity"]] > order[current["severity"]]:
                current["severity"] = flag["severity"]
            if flag["reason"] not in current["reason"]:
                current["reason"] += "; " + flag["reason"]
    flags = sorted(merged.values(), key=lambda f:f["kind"])
    high = any(f["severity"] == "HIGH" for f in flags)
    med_count = sum(1 for f in flags if f["severity"] == "MED")
    return {"flags": flags, "at_risk": high or med_count >= 2,
            "risk_level": "HIGH" if high else ("MED" if med_count >= 2 else ("WATCH" if flags else "SAFE"))}

def evaluate_batch(rows, thresholds=Thresholds()):
    return {r["student_id"]: evaluate_student(**{k:v for k,v in r.items() if k!="student_id"}, thresholds=thresholds) for r in rows}
