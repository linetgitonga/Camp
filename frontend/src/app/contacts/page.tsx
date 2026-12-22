"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Gate } from "@/lib/auth";

type Contact = {
  id: string;
  full_name: string;
  phone_e164: string;
  support_score: number;
  consent_state?: string;
};

export default function ContactsPage() {
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [csv, setCsv] = useState("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");

  const load = () => api("/api/contacts/").then((d) => setContacts(d as Contact[]));
  useEffect(() => {
    load().catch(() => {});
  }, []);

  const doImport = async () => {
    setError("");
    setOk("");
    try {
      const rows = csv
        .split("\n")
        .map((l) => l.trim())
        .filter(Boolean)
        .map((l) => {
          const [name, phone, consent_source, consent_date] = l.split(",").map((s) => s.trim());
          return { name, phone, consent_source, consent_date };
        });
      const region = prompt("Region UUID for import?");
      const res = (await api("/api/contacts/import_csv/", {
        method: "POST",
        body: JSON.stringify({ rows, region_id: region }),
      })) as { imported: number };
      setOk(`Imported ${res.imported} contacts`);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Import failed");
    }
  };

  return (
    <main>
      <h1>Contacts</h1>
      <Gate action="contact.write">
        <textarea
          aria-label="csv"
          rows={4}
          cols={60}
          placeholder="name,phone,consent_source,consent_date (one per line)"
          value={csv}
          onChange={(e) => setCsv(e.target.value)}
        />
        <button onClick={doImport}>Import CSV</button>
      </Gate>
      {error && <p role="alert">{error}</p>}
      {ok && <p>{ok}</p>}
      <ul>
        {contacts.map((c) => (
          <li key={c.id}>
            {c.full_name} — {c.phone_e164} — consent: {c.consent_state ?? "unknown"}
          </li>
        ))}
      </ul>
    </main>
  );
}
