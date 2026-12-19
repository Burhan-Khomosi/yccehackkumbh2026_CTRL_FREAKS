import { apiClient } from "./client";
import type {
  ActionPlanItem,
  AuditEntry,
  AuthUser,
  DisruptionResult,
  EscalationItem,
  GrievanceItem,
  GroundTruthEval,
  JudgeOverview,
  MeetingItem,
  MentorLoad,
  RequestItem,
  RiskFlagItem,
  RiskSummary,
  ScheduleEntry,
  ScheduleMeta,
  StudentRecord,
  StudentSummary,
} from "../types";

export async function loginApi(email: string, password: string) {
  const { data } = await apiClient.post<{ access_token: string; token_type: string; user: AuthUser }>(
    "/auth/login",
    { email, password }
  );
  return data;
}

export async function fetchMeApi() {
  const { data } = await apiClient.get<AuthUser>("/auth/me");
  return data;
}

export async function fetchHealthApi() {
  const rootUrl = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8001/api/v1").replace(/\/api\/v1\/?$/, "");
  const { data } = await apiClient.get<{ status: string; database: string }>(`${rootUrl}/health`);
  return data;
}

// Students
export async function fetchStudents() {
  const { data } = await apiClient.get<StudentRecord[]>("/students");
  return data;
}

export async function fetchStudent(id: number) {
  const { data } = await apiClient.get<StudentRecord>(`/students/${id}`);
  return data;
}

export async function fetchStudentSummary(id: number) {
  const { data } = await apiClient.get<StudentSummary>(`/students/${id}/summary`);
  return data;
}

// Mentors & Mentoring
export async function allocateMentors() {
  const { data } = await apiClient.post<{ allocated: number; unallocated: number[] }>("/mentors/allocate");
  return data;
}

export async function fetchMentorLoads() {
  const { data } = await apiClient.get<MentorLoad[]>("/mentors/loads");
  return data;
}

export async function fetchMeetings() {
  const { data } = await apiClient.get<MeetingItem[]>("/meetings");
  return data;
}

export async function createMeeting(payload: {
  student_id: number;
  date: string;
  notes?: string;
  action_items: string[];
}) {
  const { data } = await apiClient.post("/meetings", payload);
  return data;
}

export async function fetchActionPlans() {
  const { data } = await apiClient.get<ActionPlanItem[]>("/action-plans");
  return data;
}

export async function createActionPlan(payload: { student_id: number; text: string; due_date?: string }) {
  const { data } = await apiClient.post("/action-plans", payload);
  return data;
}

export async function updateActionPlan(id: number, status: string) {
  const { data } = await apiClient.patch(`/action-plans/${id}`, { status });
  return data;
}

export async function fetchEscalations() {
  const { data } = await apiClient.get<EscalationItem[]>("/escalations");
  return data;
}

export async function createEscalation(payload: { student_id: number; reason: string }) {
  const { data } = await apiClient.post("/escalations", payload);
  return data;
}

export async function updateEscalation(id: number, payload: { status?: string; escalate_to_admin?: boolean }) {
  const { data } = await apiClient.patch(`/escalations/${id}`, payload);
  return data;
}

// Risk
export async function fetchRiskFlags() {
  const { data } = await apiClient.get<RiskFlagItem[]>("/risk/flags");
  return data;
}

export async function fetchRiskSummary() {
  const { data } = await apiClient.get<RiskSummary>("/risk/summary");
  return data;
}

export async function recomputeRisk() {
  const { data } = await apiClient.post<{
    students_scanned: number;
    at_risk_students: number;
    active_flags: number;
    message: string;
  }>("/risk/recompute");
  return data;
}

// Schedule & Repair
export async function fetchSchedule() {
  const { data } = await apiClient.get<ScheduleEntry[]>("/schedule");
  return data;
}

export async function fetchScheduleMeta() {
  const { data } = await apiClient.get<ScheduleMeta>("/schedule/meta");
  return data;
}

export async function fetchScheduleConflicts() {
  const { data } = await apiClient.get<{ conflict_count: number; conflicts: unknown[] }>("/schedule/conflicts");
  return data;
}

export async function fetchDisruptions() {
  const { data } = await apiClient.get<
    {
      id: number;
      kind: string;
      target_name: string;
      timeslot_labels: string[];
      note: string | null;
      resolved: boolean;
      created_at: string;
    }[]
  >("/schedule/disruptions");
  return data;
}

export async function generateSchedule() {
  const { data } = await apiClient.post<{ scheduled: number; conflict_count: number }>("/schedule/generate");
  return data;
}

export async function triggerDisruption(payload: {
  kind: "ROOM" | "FACULTY";
  room_id?: number;
  faculty_id?: number;
  timeslot_ids: number[];
  note?: string;
}) {
  const { data } = await apiClient.post<DisruptionResult>("/schedule/disruptions", payload);
  return data;
}

// Development & Placements
export async function fetchSkills() {
  return (await apiClient.get<{ id: number; student_id: number; name: string; level: string }[]>("/dev/skills")).data;
}
export async function addSkill(payload: { name: string; level: string }) {
  return (await apiClient.post("/dev/skills", payload)).data;
}

export async function fetchCertifications() {
  return (
    await apiClient.get<
      { id: number; student_id: number; title: string; issuer: string; issued_on: string | null }[]
    >("/dev/certifications")
  ).data;
}
export async function addCertification(payload: { title: string; issuer: string; issued_on?: string }) {
  return (await apiClient.post("/dev/certifications", payload)).data;
}

export async function fetchProjects() {
  return (
    await apiClient.get<
      { id: number; student_id: number; title: string; description: string | null; link: string | null }[]
    >("/dev/projects")
  ).data;
}
export async function addProject(payload: { title: string; description?: string; link?: string }) {
  return (await apiClient.post("/dev/projects", payload)).data;
}

export async function fetchHackathons() {
  return (
    await apiClient.get<{ id: number; student_id: number; name: string; result: string | null }[]>("/dev/hackathons")
  ).data;
}
export async function addHackathon(payload: { name: string; result?: string }) {
  return (await apiClient.post("/dev/hackathons", payload)).data;
}

export async function fetchInternships() {
  return (
    await apiClient.get<
      { id: number; student_id: number; company: string; role: string; from_date: string; to_date: string }[]
    >("/dev/internships")
  ).data;
}
export async function addInternship(payload: { company: string; role: string; from_date: string; to_date: string }) {
  return (await apiClient.post("/dev/internships", payload)).data;
}

export async function fetchClubCatalog() {
  return (await apiClient.get<{ id: number; name: string }[]>("/dev/clubs/catalog")).data;
}
export async function fetchClubs() {
  return (
    await apiClient.get<{ id: number; student_id: number; club_id: number; club: string; credits: number }[]>(
      "/dev/clubs"
    )
  ).data;
}
export async function joinClub(payload: { club_id: number; credits: number }) {
  return (await apiClient.post("/dev/clubs", payload)).data;
}

export async function fetchGrowthPlans() {
  return (
    await apiClient.get<
      { id: number; student_id: number; semester: number; goals: { goals?: string[] }; status: string }[]
    >("/dev/growth-plans")
  ).data;
}
export async function saveGrowthPlan(payload: { semester: number; goals_json: { goals: string[] }; status: string }) {
  return (await apiClient.post("/dev/growth-plans", payload)).data;
}

export async function fetchPlacements() {
  return (
    await apiClient.get<
      {
        id: number;
        student_id: number;
        roll_no: string;
        student_name: string;
        department_id: number;
        company: string;
        status: string;
        package: number | null;
      }[]
    >("/dev/placements")
  ).data;
}

export async function createPlacement(payload: {
  student_id: number;
  company: string;
  status: string;
  package?: number;
}) {
  return (await apiClient.post("/dev/placements", payload)).data;
}

export async function fetchPlacementReadiness(studentId: number) {
  return (
    await apiClient.get<{
      student_id: number;
      score: number;
      label: string;
      components: { skills: number; certifications: number; projects: number; internships: number };
      suggestions: string[];
    }>(`/dev/placement-readiness/${studentId}`)
  ).data;
}

// Workflows
export async function fetchRequests() {
  return (await apiClient.get<RequestItem[]>("/requests")).data;
}
export async function createRequest(payload: { type: string; details?: string }) {
  return (await apiClient.post("/requests", payload)).data;
}
export async function decideRequest(id: number, status: "APPROVED" | "REJECTED") {
  return (await apiClient.patch(`/requests/${id}/decision`, { status })).data;
}

export async function fetchGrievances() {
  return (await apiClient.get<GrievanceItem[]>("/grievances")).data;
}
export async function createGrievance(payload: { category: string; text: string }) {
  return (await apiClient.post("/grievances", payload)).data;
}
export async function updateGrievance(id: number, status: string) {
  return (await apiClient.patch(`/grievances/${id}`, { status })).data;
}
export async function fetchGrievanceSla() {
  return (
    await apiClient.get<{
      open: number;
      overdue: number;
      items: { id: number; student_id: number; category: string; status: string; assigned_role: string; sla_due_at: string; overdue: boolean }[];
    }>("/grievances/sla")
  ).data;
}

// Audit & Judge
export async function fetchAuditLogs() {
  return (await apiClient.get<AuditEntry[]>("/audit")).data;
}

export async function fetchJudgeOverview() {
  return (await apiClient.get<JudgeOverview>("/judge/overview")).data;
}

export async function injectJudgeCohort(count: number, tag: string) {
  return (
    await apiClient.post<{
      injected: number;
      expected_at_risk: number;
      replaced_previous: number;
      tag: string;
      message: string;
    }>("/judge/inject-cohort", { count, tag })
  ).data;
}

export async function evaluateJudgeGroundTruth(cohort: "seed" | "injected") {
  return (
    await apiClient.get<GroundTruthEval>(`/judge/evaluate-ground-truth?cohort=${cohort}`)
  ).data;
}
