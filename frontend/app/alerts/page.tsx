"use client";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import NetworkGraph from "@/components/NetworkGraph";
import { Dial, Panel, Pill, Reasons, Waiting } from "@/components/ui";
import { Alert, Network, call, inr, useApi, when } from "@/lib/api";

type Detail = Alert & { network: Network; history: { target: string; amount: number; score: number }[] };
const STATUS = { open: "Open", investigating: "Investigating", confirmed_fraud: "Confirmed fraud", false_alarm: "False alarm" };

export default function Page() {
  return <Suspense><Cases /></Suspense>;
}

function Cases() {
  const [filter, setFilter] = useState("");
  const [picked, setPicked] = useState("");
  const [search, setSearch] = useState("");
  const list = useApi<Alert[]>(`/alerts?limit=200${filter ? `&status=${filter}` : ""}${search ? `&search=${encodeURIComponent(search)}` : ""}`, 5000);
  const params = useSearchParams();
  useEffect(() => { setPicked(params.get("id") ?? ""); setSearch(params.get("q") ?? ""); }, [params]);
  if (!list.data) return <Waiting error={list.error} />;
  const id = picked || list.data[0]?.txn_id;
  return (
    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[360px_minmax(0,1fr)]">
      <Panel title="Case queue" aside={`${list.data.length} shown`}>
        <select aria-label="Filter by status" value={filter} onChange={(e) => { setFilter(e.target.value); setPicked(""); }}>
          <option value="">All statuses</option>
          {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <ul className="mt-3 max-h-[320px] overflow-y-auto lg:max-h-[900px]">
          {list.data.map((a) => (
            <li key={a.txn_id}>
              <button onClick={() => setPicked(a.txn_id)} aria-pressed={id === a.txn_id}
                className={`flex w-full cursor-pointer items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left ${id === a.txn_id ? "bg-line" : "hover:bg-ink"}`}>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold">{inr(a.amount)} to {a.payee.replace("@upi", "")}</span>
                  <span className="block text-xs text-mute">{when(a.ts)}, {STATUS[a.status as keyof typeof STATUS]}</span>
                </span>
                <Pill band={a.band} score={a.score} />
              </button>
            </li>
          ))}
        </ul>
        {!list.data.length && <p className="mt-3 text-sm text-mute">No matching cases. Change the filter or search.</p>}
      </Panel>
      {id ? <Case key={id} id={id} onChange={list.reload} /> : <div className="panel text-mute">Select a case to investigate.</div>}
    </div>
  );
}

function Case({ id, onChange }: { id: string; onChange: () => void }) {
  const { data: a, error, reload } = useApi<Detail>(`/alerts/${id}`);
  const [summary, setSummary] = useState<{ source: string; text: string }>();
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [failed, setFailed] = useState("");
  if (!a) return <Waiting error={error} />;

  const save = async (body: object) => {
    try { await call(`/alerts/${id}`, "PATCH", body); setFailed(""); reload(); onChange(); return true; }
    catch { setFailed("Not saved. Viewers cannot change cases; otherwise check that the API is running."); return false; }
  };
  const ask = async () => {
    setBusy(true);
    try { setSummary(await call(`/alerts/${id}/summary`, "POST")); }
    catch { setFailed("Could not write the summary. Viewers cannot request summaries."); }
    setBusy(false);
  };

  return (
    <div className="space-y-4">
      <Panel>
        <div className="flex flex-wrap items-center gap-6">
          <Dial score={a.score} size={150} />
          <div className="min-w-0 flex-1">
            <h1 className="display text-3xl font-extrabold">{inr(a.amount)}</h1>
            <p className="mt-1 break-words">{a.payer} paid {a.payee}</p>
            <p className="text-sm text-mute">{when(a.ts)} from {a.city}, {a.channel === "collect" ? "collect request" : "payment"}, {a.txn_id}</p>
            <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Case status">
              {Object.entries(STATUS).map(([k, v]) => <button key={k} className="btn" aria-pressed={a.status === k} onClick={() => save({ status: k })}>{v}</button>)}
            </div>
            {failed && <p className="mt-2 text-sm text-high">{failed}</p>}
          </div>
        </div>
      </Panel>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Panel title="Why it was flagged" aside="SHAP contributions"><Reasons items={a.reasons} /></Panel>
        <Panel title="Investigation assistant" aside={summary?.source}>
          {summary ? <p className="whitespace-pre-wrap text-sm leading-relaxed">{summary.text}</p>
            : <p className="text-sm text-mute">Get a plain summary of the pattern and suggested next steps.</p>}
          <div className="mt-4 flex flex-wrap gap-2">
            <button className="btn primary" onClick={ask} disabled={busy}>{busy ? "Writing…" : "Summarise case"}</button>
            <a className="btn" href={`/api/alerts/${id}/report`}>Download report</a>
          </div>
        </Panel>
      </div>
      <Panel title="Money trail" aside="Accounts linked to the receiver"><NetworkGraph network={a.network} /></Panel>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Panel title="Sender's recent payments">
          <table className="w-full text-sm"><tbody>
            {a.history.slice(-8).reverse().map((h, i) => (
              <tr key={i}><td>{h.target}</td><td>{inr(h.amount)}</td><td className="text-right">{h.score}</td></tr>
            ))}
          </tbody></table>
        </Panel>
        <Panel title="Case notes">
          {a.notes.map((n, i) => <p key={i} className="mb-2 text-sm">{n.text} <span className="text-mute">({when(n.at)})</span></p>)}
          <textarea aria-label="New note" rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="What did you check?" />
          <button className="btn mt-2" disabled={!note.trim()} onClick={async () => { if (await save({ note })) setNote(""); }}>Add note</button>
        </Panel>
      </div>
    </div>
  );
}
