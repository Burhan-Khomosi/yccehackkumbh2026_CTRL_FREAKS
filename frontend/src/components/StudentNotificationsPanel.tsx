import { useEffect, useState } from "react";
import { campusHeaders, fetchNotifications } from "../api/campus";

export function StudentNotificationsPanel({ apiBase, userRef }: { apiBase: string; userRef: string }) {
  const [items, setItems] = useState<any[]>([]);
  const [unread, setUnread] = useState(0);

  async function load() {
    const data = await fetchNotifications(apiBase, { ref: userRef, role: "STUDENT" });
    setItems(data.items);
    setUnread(data.unread);
  }

  useEffect(() => { load(); }, [userRef]);

  async function markAllRead() {
    await fetch(`${apiBase}/notifications/read`, {
      method: "POST",
      headers: { ...campusHeaders(userRef, "STUDENT"), "Content-Type": "application/json" },
      body: JSON.stringify({ mark_all: true }),
    });
    load();
  }

  return (
    <section>
      <h3>Notifications ({unread})</h3>
      <button onClick={markAllRead}>Mark all read</button>
      <ul>
        {items.map((n) => (
          <li key={n.id}>
            <strong>[{n.category}] {n.title}</strong>
            {n.body && <p>{n.body}</p>}
            {n.due_at && <small>Due: {n.due_at}</small>}
          </li>
        ))}
      </ul>
    </section>
  );
}