"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Gate } from "@/lib/auth";

type Campaign = { id: string; name: string; status: string };

export default function SmsPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [precheck, setPrecheck] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/api/sms/campaigns/").then((d) => setCampaigns(d as Campaign[])).catch(() => {});
  }, []);

  const runPrecheck = async (id: string) => {
    setError("");
    try {
      const res = await api(`/api/sms/campaigns/${id}/pre_check/`, { method: "POST" });
      setPrecheck(res as Record<string, unknown>);
    } catch (e) {
      const detail = (e as Error & { detail?: unknown }).detail;
      if (detail) setPrecheck(detail as Record<string, unknown>);
      setError(e instanceof Error ? e.message : "Pre-check failed");
    }
  };

  const send = async (id: string) => {
    setError("");
    try {
      await api(`/api/sms/campaigns/${id}/send/`, { method: "POST" });
      setPrecheck({ sent: true });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Send blocked");
    }
  };

  return (
    <main>
      <h1>SMS Campaigns</h1>
      {error && <p role="alert">{error}</p>}
      <ul>
        {campaigns.map((c) => (
          <li key={c.id}>
            {c.name} ({c.status}){" "}
            <Gate action="sms.send">
              <button onClick={() => runPrecheck(c.id)}>Pre-check</button>
              <button onClick={() => send(c.id)}>Send</button>
            </Gate>
          </li>
        ))}
      </ul>
      {precheck && <pre>{JSON.stringify(precheck, null, 2)}</pre>}
    </main>
  );
}
