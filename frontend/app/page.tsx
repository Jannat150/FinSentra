"use client";
import { Sparkles } from "lucide-react";
import Link from "next/link";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import IndiaMap, { City } from "@/components/IndiaMap";
import NetworkGraph from "@/components/NetworkGraph";
import { Panel, Pill, Waiting } from "@/components/ui";
import { Alert, Band, COLORS, Network, Txn, inr, useApi, when } from "@/lib/api";

type Overview = {
  scored: number; bands: Partial<Record<Band, number>>; alerts: number; open_alerts: number; value_at_risk: number; avg_score: number; remaining: number;
  daily: { day: string; scored: number; flagged: number; high: number; avg: number }[];
  cities: City[]; customers: { total: number; high: number; suspicious: number; safe: number };
  recent: Alert[]; today: number; high_open: number; flagged_value: number; feed: Txn[]; receivers: { name: string; count: number }[]; signals: { name: string; count: number }[];
  model: { precision: number; recall: number; pr_auc: number; false_alarms_per_1000: number };
  spotlight: { alert: Alert; network: Network } | null;
};
const NAMES: Record<string, string> = {
  accounts_on_device: "Shared device", payee_passthrough: "Money moved straight on", is_new_device: "New device",
  payee_age_days: "Young receiving account", amount_vs_usual: "Unusual amount", payee_senders_24h: "Many senders, one account",
  is_new_payee: "First-time payee", txns_last_1h: "Rapid payments", log_amount: "Large amount", is_collect_request: "Collect request",
  spend_24h_vs_usual: "Daily spend spike", km_from_last: "Location jump", travel_speed_kmh: "Impossible travel",
  txns_last_24h: "Busy day", is_night: "Night-time",
};
const tip = { background: "#0a1020", border: "1px solid #25344d", borderRadius: 8, fontSize: 12 };
const axis = { stroke: COLORS.muted, fontSize: 11, tickLine: false, axisLine: false };
const short = (s: string) => s.replace("@upi", "");

const kind = (f?: string) =>
  ["payee_passthrough", "payee_senders_24h", "payee_age_days", "accounts_on_device", "is_new_payee"].includes(f ?? "") ? "Connected account activity"
  : ["is_new_device", "km_from_last", "travel_speed_kmh", "is_night", "is_collect_request"].includes(f ?? "") ? "Behavioural anomaly"
  : "Unusual transfer pattern";

function Spark({ data, k, color }: { data: object[]; k: string; color: string }) {
  return (
    <ResponsiveContainer height={38}>
      <AreaChart data={data}>
        <Area dataKey={k} stroke={color} fill={color} fillOpacity={0.12} strokeWidth={2} dot={false} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

function Donut({ parts, total, label }: { parts: [string, number, string][]; total: number; label: string }) {
  return (
    <div className="flex items-center gap-4">
      <div className="relative size-32 shrink-0">
        <ResponsiveContainer>
          <PieChart>
            <Pie data={parts.map(([name, value]) => ({ name, value }))} dataKey="value" innerRadius={44} outerRadius={60} stroke="none" isAnimationActive={false}>
              {parts.map(([n, , c]) => <Cell key={n} fill={c} />)}
            </Pie>
          </PieChart>
        </ResponsiveContainer>
        <div className="absolute inset-0 grid place-content-center text-center">
          <b className="text-lg">{total.toLocaleString("en-IN")}</b><span className="text-[10px] text-mute">{label}</span>
        </div>
      </div>
      <ul className="flex-1 space-y-2 text-xs">
        {parts.map(([n, v, c]) => (
          <li key={n} className="flex items-center gap-2">
            <span className="size-2.5 rounded-sm" style={{ background: c }} />{n}
            <span className="ml-auto whitespace-nowrap text-mute">{v.toLocaleString("en-IN")} ({total ? ((v / total) * 100).toFixed(1) : 0}%)</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const Meter = ({ label, value, note }: { label: string; value: number; note: string }) => (
  <div>
    <div className="flex justify-between text-xs"><span>{label}</span><b>{note}</b></div>
    <div className="mt-1.5 h-1.5 rounded-full bg-line"><div className="h-full rounded-full bg-accent" style={{ width: `${Math.min(value, 1) * 100}%` }} /></div>
  </div>
);

export default function Home() {
  const { data: d, error } = useApi<Overview>("/overview", 2500);
  if (!d) return <Waiting error={error} />;
  const high = d.bands.high ?? 0, mid = d.bands.suspicious ?? 0, safe = d.bands.safe ?? 0;
  const spot = d.spotlight;
  const cards = [
    ["Transactions", d.today.toLocaleString("en-IN"), "Latest day of activity", COLORS.safe, "scored"],
    ["High-risk alerts", d.high_open.toLocaleString("en-IN"), "Requires review", COLORS.high, "high"],
    ["Risk detected", d.flagged_value >= 100000 ? `₹${(d.flagged_value / 100000).toFixed(2)}L` : inr(d.flagged_value), "Flagged transaction value", COLORS.suspicious, "flagged"],
    ["Model precision", `${(d.model.precision * 100).toFixed(1)}%`, "Measured on held-out test days", COLORS.blue, "avg"],
  ] as const;
  const maxReceiver = Math.max(...d.receivers.map((r) => r.count), 1);
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {cards.map(([title, value, note, color, key]) => (
          <div key={title} className="panel">
            <div className="text-sm text-mute">{title}</div>
            <div className="mt-1 text-3xl font-bold" style={{ color }}>{value}</div>
            <div className="text-xs text-mute">{note}</div>
            <Spark data={d.daily} k={key} color={color} />
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Panel title="Recent risk alerts" aside={<Link href="/alerts" className="text-accent">View all</Link>}>
          <ul>{d.recent.slice(0, 4).map((a) => (
            <li key={a.txn_id} className="border-t border-line first:border-0">
              <Link href={`/alerts?id=${a.txn_id}`} className="flex items-center justify-between gap-3 py-3 hover:text-accent">
                <span><b className="block text-sm">{kind(a.reasons[0]?.feature)}</b><span className="text-xs text-mute">{a.txn_id}, {inr(a.amount)}, {when(a.ts)}</span></span>
                <span className="rounded-md border px-2.5 py-1 text-xs font-bold" style={{ color: COLORS[a.band], borderColor: COLORS[a.band] }}>{a.band === "high" ? "HIGH" : "MEDIUM"}</span>
              </Link>
            </li>
          ))}</ul>
        </Panel>
        <Panel title="Fraud intelligence engine" aside={<span className="text-accent">● Active</span>}>
          <ul className="space-y-2.5 text-sm">
            {[["XGBoost classifier", "Scoring"], ["Isolation Forest", "Anomalies"], ["Network rules", "Account links"], ["SHAP", "Explanations"]].map(([n, v]) => (
              <li key={n} className="flex justify-between gap-3"><span>{n}</span><span className="text-mute">{v}</span></li>
            ))}
          </ul>
          <p className="mt-4 text-xs text-mute">{d.scored.toLocaleString("en-IN")} payments scored. {d.open_alerts} cases open.</p>
        </Panel>
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2 2xl:grid-cols-[1.5fr_1fr_1fr]">
        <Panel title="India risk map" aside="Hover a city" className="flex flex-col lg:row-span-2 2xl:row-span-1"><IndiaMap cities={d.cities} /></Panel>
        <div className="space-y-3">
          <Panel title="Payments by risk level">
            <Donut total={d.scored} label="scored" parts={[["High", high, COLORS.high], ["Suspicious", mid, COLORS.suspicious], ["Safe", safe, COLORS.safe]]} />
          </Panel>
          <Panel title="Flagged payments over time" aside="Daily">
            <ResponsiveContainer height={170}>
              <AreaChart data={d.daily}>
                <CartesianGrid stroke={COLORS.line} vertical={false} />
                <XAxis dataKey="day" {...axis} /><YAxis width={26} allowDecimals={false} {...axis} />
                <Tooltip contentStyle={tip} />
                <Area dataKey="flagged" stroke={COLORS.safe} fill={COLORS.safe} fillOpacity={0.18} strokeWidth={2} isAnimationActive={false} />
              </AreaChart>
            </ResponsiveContainer>
          </Panel>
        </div>
        <Panel title="Top receiving accounts" aside="By flagged payments">
          <ul className="space-y-3.5">
            {d.receivers.map((r, i) => (
              <li key={r.name}>
                <Link href={`/alerts?q=${encodeURIComponent(r.name)}`} className="grid grid-cols-[1fr_80px_28px] items-center gap-3 text-xs hover:text-accent">
                  <span className="truncate">{short(r.name)}</span>
                  <span className="h-1.5 rounded-full bg-line"><span className="block h-full rounded-full" style={{ width: `${(r.count / maxReceiver) * 100}%`, background: i < 3 ? COLORS.high : COLORS.suspicious }} /></span>
                  <b className="text-right">{r.count}</b>
                </Link>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      <div className="grid grid-cols-1 gap-3 xl:grid-cols-[1.4fr_1fr]">
        <Panel title="Transaction monitoring" aside={<span className="text-accent">● {d.remaining ? "Live replay" : "Replay finished"}</span>}>
          <div className="overflow-x-auto"><table className="w-full text-xs">
            <thead><tr><th>From</th><th>To</th><th>Amount</th><th>City</th><th>Risk</th></tr></thead>
            <tbody>{d.feed.map((t) => (
              <tr key={t.txn_id}><td>{short(t.payer)}</td><td>{short(t.payee)}</td><td>{inr(t.amount)}</td><td className="text-mute">{t.city}</td><td><Pill band={t.band} score={t.score} /></td></tr>
            ))}</tbody>
          </table></div>
        </Panel>
        <Panel title="AI risk intelligence" aside="Top open case">
          {spot ? (
            <>
              <div className="flex items-center gap-2 font-semibold text-accent"><Sparkles size={16} />{NAMES[spot.alert.reasons[0]?.feature] ?? "Risky pattern"} detected</div>
              <p className="mt-2 text-xs">{inr(spot.alert.amount)} from {short(spot.alert.payer)} to {short(spot.alert.payee)}.</p>
              <div className="my-3"><Meter label="Classifier probability" value={spot.alert.components.classifier} note={`${Math.round(spot.alert.components.classifier * 100)}%`} /></div>
              <ul className="space-y-1.5 text-xs text-mute">{spot.alert.reasons.slice(0, 3).map((r) => <li key={r.text}>• {r.text}</li>)}</ul>
              <Link className="btn primary mt-3 w-full text-center" href={`/alerts?id=${spot.alert.txn_id}`}>Open investigation</Link>
            </>
          ) : <p className="text-xs text-mute">No open cases.</p>}
        </Panel>
      </div>

      {spot && (
        <Panel title={`Money trail around ${short(spot.alert.payee)}`} aside={<Link href="/network" className="text-accent">Explore</Link>}>
          <NetworkGraph network={spot.network} height={360} />
        </Panel>
      )}

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 2xl:grid-cols-4">
        <Panel title="Customer risk distribution" aside="Worst score each">
          <Donut total={d.customers.total} label="customers" parts={[["High", d.customers.high, COLORS.high], ["Suspicious", d.customers.suspicious, COLORS.suspicious], ["Safe", d.customers.safe, COLORS.safe]]} />
        </Panel>
        <Panel title="Risk score trend" aside="Daily average">
          <ResponsiveContainer height={140}>
            <AreaChart data={d.daily}>
              <CartesianGrid stroke={COLORS.line} vertical={false} />
              <XAxis dataKey="day" {...axis} /><YAxis width={30} {...axis} />
              <Tooltip contentStyle={tip} />
              <Area dataKey="avg" stroke={COLORS.blue} fill={COLORS.blue} fillOpacity={0.15} strokeWidth={2} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </Panel>
        <Panel title="Model health" aside="Held-out test days">
          <div className="space-y-4">
            <Meter label="Precision" value={d.model.precision} note={`${(d.model.precision * 100).toFixed(1)}%`} />
            <Meter label="Recall" value={d.model.recall} note={`${(d.model.recall * 100).toFixed(1)}%`} />
            <Meter label="PR-AUC" value={d.model.pr_auc} note={d.model.pr_auc.toFixed(3)} />
          </div>
        </Panel>
        <Panel title="Top fraud signals" aside="Main reason per alert">
          <ResponsiveContainer height={140}>
            <BarChart data={d.signals.map((s) => ({ ...s, label: NAMES[s.name] ?? s.name }))} layout="vertical">
              <XAxis type="number" hide /><YAxis type="category" dataKey="label" width={140} {...axis} />
              <Tooltip contentStyle={tip} cursor={{ fill: "#ffffff0a" }} />
              <Bar dataKey="count" fill={COLORS.safe} radius={4} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </Panel>
      </div>
    </div>
  );
}
