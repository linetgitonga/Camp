"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Gate, useAuth } from "@/lib/auth";

export default function Home() {
  const { me } = useAuth();
  const [stats, setStats] = useState<{ contacts?: number; odpc_status?: string }>({});
  useEffect(() => {
    Promise.allSettled([api("/api/contacts/"), api("/api/compliance/")]).then(([c, o]) => {
      const contacts = c.status === "fulfilled" ? (c.value as unknown[]) : undefined;
      const comp = o.status === "fulfilled" ? (o.value as { odpc_status?: string }) : undefined;
      setStats({
        contacts: Array.isArray(contacts) ? contacts.length : undefined,
        odpc_status: comp?.odpc_status,
      });
    });
  }, []);
  return (
    <main>
      <h1>Campaign Dashboard</h1>
      <p>Tenant: {me?.tenant_id || "—"}</p>
      <p>Contacts: {stats.contacts ?? "—"}</p>
      <p>ODPC: {stats.odpc_status ?? "—"}</p>
      <Gate action="sms.send">
        <p>SMS sending available to your role.</p>
      </Gate>
    </main>
  );
}
