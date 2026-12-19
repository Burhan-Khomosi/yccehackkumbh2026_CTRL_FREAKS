import { useState } from "react";
import { uploadTimetable } from "../api/campus";

export function HodTimetableUpload({ apiBase, userRef }: { apiBase: string; userRef: string }) {
  const [department, setDepartment] = useState("CSE");
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState("");

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setStatus("Uploading...");
    try {
      await uploadTimetable(apiBase, { ref: userRef, role: "HOD" }, { department, title, file });
      setStatus("Uploaded");
    } catch (err) {
      setStatus((err as Error).message);
    }
  }

  return (
    <form onSubmit={onSubmit}>
      <input value={department} onChange={(e) => setDepartment(e.target.value)} placeholder="Department" required />
      <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Title (optional)" />
      <input type="file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} required />
      <button type="submit">Upload Timetable</button>
      {status && <p>{status}</p>}
    </form>
  );
}