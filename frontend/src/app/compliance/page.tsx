"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function CompliancePage() {
  const [status, setStatus] = useState<Record<string, unknown> | null>(null);
  useEffect(() => {
    api("/api/compliance/").then((d) => setStatus(d as Record<string, unknown>)).catch(() => {});
  }, []);
  return (
    <main>
      <h1>Compliance Status</h1>
      <pre>{JSON.stringify(status, null, 2)}</pre>
    </main>
  );
}
