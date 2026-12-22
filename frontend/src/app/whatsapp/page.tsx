"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Group = { id: string; name: string; member_count: number; status: string };

export default function WhatsappPage() {
  const [groups, setGroups] = useState<Group[]>([]);
  useEffect(() => {
    api("/api/whatsapp/groups/").then((d) => setGroups(d as Group[])).catch(() => {});
  }, []);
  return (
    <main>
      <h1>WhatsApp Groups (manual registry only — no API sending)</h1>
      <ul>
        {groups.map((g) => (
          <li key={g.id}>
            {g.name} — {g.member_count}/32 — {g.status}
          </li>
        ))}
      </ul>
    </main>
  );
}
