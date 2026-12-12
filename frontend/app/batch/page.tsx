"use client";
import { useState } from "react";
import { Panel, Pill } from "@/components/ui";
import { Band, call, inr } from "@/lib/api";

const SAMPLE = `payer,payee,amount,city,device,channel
user0007@upi,shop001@upi,250,Delhi,dev-user0007,pay
user0007@upi,newacct@upi,48000,Guwahati,unknown-phone,pay
user0007@upi,newacct@upi,52000,Guwahati,unknown-phone,pay
user0012@upi,refund-desk@upi,15000,Mumbai,dev-user0012,collect`;
type Out = { milliseconds: number; rows: { payer: string; payee: string; amount: number; score: number; band: Band; reason: string }[] };

export default function Batch() {
  const [csv, setCsv] = useState(SAMPLE);
  const [out, setOut] = useState<Out>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const run = async () => {
    const [head, ...lines] = csv.trim().split(/\r?\n/);
    const keys = head.split(",").map((k) => k.trim());
    const rows = lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [keys[i], keys[i] === "amount" || keys[i] === "ts" ? Number(v) : v.trim()])));
    setBusy(true);
    try { setOut(await call<Out>("/score/batch", "POST", { rows })); setError(""); }
    catch { setError("Could not score. Use the sample's columns, a supported city and at most 500 rows."); setOut(undefined); }
    setBusy(false);
  };
  return (
    <div className="space-y-3">
      <Panel title="Score a CSV" aside="Up to 500 payments">
        <input type="file" accept=".csv" aria-label="Upload CSV" onChange={async (e) => { const f = e.target.files?.[0]; if (f) setCsv(await f.text()); }} />
        <textarea aria-label="CSV content" className="mt-3 font-mono text-xs" rows={8} value={csv} onChange={(e) => setCsv(e.target.value)} />
        <button className="btn primary mt-3" onClick={run} disabled={busy}>{busy ? "Scoring…" : "Score payments"}</button>
        {error && <p className="mt-2 text-sm text-high">{error}</p>}
      </Panel>
      {out && (
        <Panel title="Results" aside={`${out.rows.length} payments in ${out.milliseconds} ms`}>
          <div className="overflow-x-auto"><table className="w-full text-sm">
            <thead><tr><th>From</th><th>To</th><th>Amount</th><th>Risk</th><th>Main reason</th></tr></thead>
            <tbody>{out.rows.map((r, i) => <tr key={i}><td>{r.payer}</td><td>{r.payee}</td><td>{inr(r.amount)}</td><td><Pill band={r.band} score={r.score} /></td><td>{r.reason || "Nothing unusual"}</td></tr>)}</tbody>
          </table></div>
        </Panel>
      )}
    </div>
  );
}
