"use client";
import { useEffect, useState } from "react";
import { Dial, Panel, Reasons } from "@/components/ui";
import { Reason, call, inr } from "@/lib/api";

const routine = { amount: 250, payee: "known", city: "home", new_device: false, collect: false, hour: 14, rapid: 0 };
const PRESETS = {
  "Routine payment": routine,
  "Fake collect request": { ...routine, amount: 15000, payee: "new_account", collect: true },
  "Account takeover": { ...routine, amount: 45000, payee: "flagged", new_device: true, city: "Guwahati", hour: 2, rapid: 4 },
};
type Result = { score: number; reasons: Reason[]; usual_amount: number; home_city: string; components: Record<string, number> };

export default function Simulate() {
  const [form, setForm] = useState(routine);
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState("");
  const set = (k: keyof typeof routine, v: unknown) => setForm((f) => ({ ...f, [k]: v }));

  useEffect(() => {
    if (!(form.amount > 0 && form.amount <= 1000000)) { setError("Enter an amount between ₹1 and ₹10,00,000."); return; }
    let live = true;
    const t = setTimeout(() => call<Result>("/simulate", "POST", form)
      .then((r) => { if (live) { setResult(r); setError(""); } })
      .catch(() => live && setError("Cannot reach the API. Start the backend on port 8000.")), 250);
    return () => { live = false; clearTimeout(t); };
  }, [form]);

  return (
    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
      <Panel title="Build a payment" aside="The score updates as you type">
        <div className="mb-5 flex flex-wrap gap-2">
          {Object.entries(PRESETS).map(([name, p]) => <button key={name} className="btn" aria-pressed={JSON.stringify(p) === JSON.stringify(form)} onClick={() => setForm(p)}>{name}</button>)}
        </div>
        <div className="space-y-4 text-sm">
          <label className="block">Amount (₹)<input type="number" min={1} value={form.amount || ""} onChange={(e) => set("amount", Number(e.target.value))} /></label>
          <label className="block">Paying to
            <select value={form.payee} onChange={(e) => set("payee", e.target.value)}>
              <option value="known">Someone paid before</option>
              <option value="new_account">A 3-day-old account</option>
              <option value="flagged">An account collecting from many people</option>
            </select>
          </label>
          <label className="block">City
            <select value={form.city} onChange={(e) => set("city", e.target.value)}>
              <option value="home">Home city{result ? ` (${result.home_city})` : ""}</option>
              {["Delhi", "Mumbai", "Bengaluru", "Chennai", "Kolkata", "Guwahati"].map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <label className="block">Time of day: {form.hour}:00<input type="range" min={0} max={23} value={form.hour} onChange={(e) => set("hour", Number(e.target.value))} /></label>
          <label className="block">Payments in the last few minutes: {form.rapid}<input type="range" min={0} max={12} value={form.rapid} onChange={(e) => set("rapid", Number(e.target.value))} /></label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={form.new_device} onChange={(e) => set("new_device", e.target.checked)} />Sent from a new device</label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={form.collect} onChange={(e) => set("collect", e.target.checked)} />Approved a collect request</label>
        </div>
      </Panel>
      <Panel title="Risk verdict" aside={result && `Customer usually pays about ${inr(result.usual_amount)}`}>
        {error && <p className="mb-3 text-high">{error}</p>}
        {result && (
          <>
            <div className="flex justify-center py-2"><Dial score={result.score} size={260} /></div>
            <Reasons items={result.reasons} />
          </>
        )}
      </Panel>
    </div>
  );
}
