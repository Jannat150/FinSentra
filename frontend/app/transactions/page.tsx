"use client";
import { useState } from "react";
import { Panel, Pill, Waiting } from "@/components/ui";
import { Txn, inr, useApi, when } from "@/lib/api";

export default function Monitor() {
  const { data, error } = useApi<Txn[]>("/transactions", 2000);
  const [band, setBand] = useState("");
  if (!data) return <Waiting error={error} />;
  const rows = data.filter((t) => !band || t.band === band);
  return (
    <Panel title="Live transaction monitor" aside="Latest 40 payments">
      <div className="mb-3 flex flex-wrap gap-2">
        {[["", "All"], ["high", "High"], ["suspicious", "Suspicious"], ["safe", "Safe"]].map(([v, l]) => <button key={l} className="btn" aria-pressed={band === v} onClick={() => setBand(v)}>{l}</button>)}
      </div>
      <div className="overflow-x-auto"><table className="w-full text-sm">
        <thead><tr><th>Transaction</th><th>Time</th><th>From</th><th>To</th><th>Amount</th><th>City</th><th>Risk</th></tr></thead>
        <tbody>{rows.map((t) => (
          <tr key={t.txn_id}><td>{t.txn_id}</td><td>{when(t.ts)}</td><td>{t.payer}</td><td>{t.payee}</td><td>{inr(t.amount)}</td><td>{t.city}</td><td><Pill band={t.band} score={t.score} /></td></tr>
        ))}</tbody>
      </table></div>
      {!rows.length && <p className="mt-3 text-sm text-mute">No payments at this level in the latest 40. Choose All.</p>}
    </Panel>
  );
}
