"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Row = { id: number; action: string; outcome: string; created_at: string };

export default function AuditPage() {
  const [rows, setRows] = useState<Row[]>([]);
  useEffect(() => {
    api("/api/audit/").then((d) => setRows((d as { results?: Row[] }).results ?? (d as Row[]))).catch(() => {});
  }, []);
  return (
    <main>
      <h1>Audit Log (read-only)</h1>
      <ul>
        {rows.map((r) => (
          <li key={r.id}>
            {r.action} — {r.outcome} — {r.created_at}
          </li>
        ))}
      </ul>
    </main>
  );
}
