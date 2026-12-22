"use client";

import { useState } from "react";
import { api } from "@/lib/api";

export default function SentimentPage() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<unknown>(null);
  const analyze = async () => {
    const res = await api("/api/ai/sentiment/analyze/", {
      method: "POST",
      body: JSON.stringify({ texts: text.split("\n").filter(Boolean) }),
    });
    setResult(res);
  };
  return (
    <main>
      <h1>Sentiment Analysis</h1>
      <textarea aria-label="texts" rows={5} cols={60} value={text} onChange={(e) => setText(e.target.value)} />
      <button onClick={analyze}>Analyze</button>
      {result !== null && result !== undefined ? (
        <pre>{JSON.stringify(result, null, 2)}</pre>
      ) : null}
    </main>
  );
}
