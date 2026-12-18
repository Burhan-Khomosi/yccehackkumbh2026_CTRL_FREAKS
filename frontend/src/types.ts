export type Role = "STUDENT" | "MENTOR" | "HOD" | "ADMIN";

export interface AuthUser {
  id: number;
  name: string;
  email: string;
  role: Role;
  department_id: number | null;
  department_name: string | null;
  student_id: number | null;
  faculty_id: number | null;
}

export interface StudentRecord {
  id: number;
  roll_no: string;
  name: string;
  email: string;
  department_id: number;
  department_name: string;
  semester: number;
  section: string;
  cgpa: number | null;
  prev_cgpa: number | null;
  backlog_count: number;
  mentor_id: number | null;
  mentor_name: string | null;
  at_risk: boolean;
  risk_level: "SAFE" | "WATCH" | "MED" | "HIGH";
}

export interface StudentSummary {
  student_id: number;
  at_risk: boolean;
  risk_level: string;
  attendance_pct: number | null;
  risk_flags: { kind: string; severity: string; reason: string }[];
  skills_count: number;
  certifications_count: number;
  projects_count: number;
  hackathons_count: number;
  internships_count: number;
  club_credits: number;
}

export interface RiskFlagItem {
  id: number;
  student_id: number;
  roll_no: string;
  student_name: string;
  department_id: number;
  kind: string;
  severity: "LOW" | "MED" | "HIGH";
  reason: string;
  created_at: string;
  resolved: boolean;
}

export interface RiskSummary {
  total_students: number;
  at_risk_students: number;
  active_flags: number;
  by_severity: Record<string, number>;
  by_kind: Record<string, number>;
}

export interface MentorLoad {
  mentor_id: number;
  name: string;
  department_id: number;
  capacity: number;
  load: number;
}

export interface MeetingItem {
  id: number;
  student_id: number;
  roll_no: string;
  student_name: string;
  mentor_id: number;
  mentor_name: string;
  date: string;
  notes: string | null;
  action_items: string[];
}

export interface ActionPlanItem {
  id: number;
  student_id: number;
  roll_no: string;
  student_name: string;
  mentor_id: number;
  text: string;
  due_date: string | null;
  status: "OPEN" | "IN_PROGRESS" | "DONE" | "CANCELLED";
  created_at: string;
}

export interface EscalationItem {
  id: number;
  student_id: number;
  roll_no: string;
  student_name: string;
  department_id: number;
  from_role: string;
  to_role: string;
  reason: string;
  status: "OPEN" | "ACKNOWLEDGED" | "RESOLVED";
  created_at: string;
}

export interface ScheduleEntry {
  id: number;
  course_id: number;
  course_code: string;
  course: string;
  department_id: number;
  faculty_id: number;
  faculty: string;
  room_id: number;
  room: string;
  room_capacity: number;
  timeslot_id: number;
  day: "MON" | "TUE" | "WED" | "THU" | "FRI";
  period: number;
  student_group: string;
  group_size: number;
}

export interface ScheduleMeta {
  rooms: { id: number; name: string; capacity: number; type: string }[];
  timeslots: { id: number; day: string; period: number }[];
  faculty: { id: number; department_id: number; name: string }[];
}

export interface DisruptionMove {
  entry_id: number;
  course: string;
  student_group: string;
  from: { room_id: number; faculty_id: number; timeslot_id: number; room: string; faculty: string; timeslot: string };
  to: { room_id: number; faculty_id: number; timeslot_id: number; room: string; faculty: string; timeslot: string };
}

export interface DisruptionResult {
  disruption_id: number;
  moved: DisruptionMove[];
  unresolved: unknown[];
  conflict_count: number;
}

export interface RequestItem {
  id: number;
  student_id: number;
  roll_no: string;
  student_name: string;
  department_id: number;
  type: "LEAVE" | "MEDICAL" | "BONAFIDE" | "NOC";
  details: string | null;
  status: "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED";
  current_approver_role: string;
  created_at: string;
  decided_at: string | null;
}

export interface GrievanceItem {
  id: number;
  student_id: number;
  roll_no: string;
  student_name: string;
  department_id: number;
  category: string;
  text: string;
  status: "OPEN" | "IN_PROGRESS" | "RESOLVED" | "ESCALATED";
  sla_due_at: string;
  assigned_role: string;
  created_at: string;
}

export interface AuditEntry {
  id: number;
  user_id: number | null;
  role: string | null;
  action: string;
  entity: string;
  entity_id: number | null;
  at: string;
}

export interface JudgeOverview {
  students_total: number;
  unassigned_students: number;
  mentor_capacity_violations: number;
  timetable_entries: number;
  timetable_conflicts: number;
  active_risk_flags: number;
  at_risk_students: number;
  disruptions_resolved: number;
  audit_entries: number;
}

export interface GroundTruthEval {
  cohort: string;
  evaluated: number;
  tp: number;
  fp: number;
  fn: number;
  tn: number;
  precision: number;
  recall: number;
  mismatches: { roll_no: string; expected: boolean; predicted: boolean }[];
}
