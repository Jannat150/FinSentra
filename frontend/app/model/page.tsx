"use client";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Panel, Waiting } from "@/components/ui";
import { COLORS, useApi } from "@/lib/api";

type Metrics = {
  data: Record<string, number>;
  comparison: { model: string; pr_auc: number; precision: number; recall: number; f1: number; false_alarms_per_1000: number; confusion: { tp: number; fp: number; fn: number; tn: number } }[];
  scenarios: { scenario: string; cases: number; recall: number }[];
  pr_curve: { recall: number; precision: number }[];
  importance: { feature: string; share: number }[];
  fraud_by_hour: { hour: number; rate: number }[];
  gnn: Record<string, number> | null;
};
const tip = { background: "#0a1020", border: "1px solid #25344d", borderRadius: 10 };
const axis = { stroke: COLORS.muted, fontSize: 12, tickLine: false };
const label = (s: string) => s.replace(/_/g, " ");

export default function ModelLab() {
  const { data: m, error } = useApi<Metrics>("/model");
  if (!m) return <Waiting error={error} />;
  return (
    <div className="space-y-4">
      <Panel>
        <h1 className="display text-3xl font-extrabold">How well does it catch fraud?</h1>
        <p className="mt-2 max-w-2xl text-mute">
          Trained on days 1–36, tuned on days 37–48, tested on days 49–60. {m.data.transactions.toLocaleString("en-IN")} simulated
          payments, {(m.data.fraud_rate * 100).toFixed(2)}% fraud. These results describe the simulation, not real UPI traffic.
        </p>
        <div className="mt-5 overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm">
            <thead><tr><th>Model</th><th>PR-AUC</th><th>Precision</th><th>Recall</th><th>F1</th><th>False alarms per 1,000 good payments</th></tr></thead>
            <tbody>{m.comparison.map((r) => (
              <tr key={r.model} className={r.model.startsWith("FinSentra") ? "font-bold text-safe" : ""}>
                <td>{r.model}</td><td>{r.pr_auc}</td><td>{r.precision}</td><td>{r.recall}</td><td>{r.f1}</td><td>{r.false_alarms_per_1000}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </Panel>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel title="Confusion matrix" aside="FinSentra ensemble, test period">
          {(() => {
            const c = m.comparison[m.comparison.length - 1].confusion;
            const cell = (label: string, n: number, color: string) => (
              <td className="text-center"><b className="display block text-2xl" style={{ color }}>{n.toLocaleString("en-IN")}</b><span className="text-xs text-mute">{label}</span></td>
            );
            return (
              <table className="w-full text-sm">
                <thead><tr><th></th><th className="text-center">Flagged</th><th className="text-center">Not flagged</th></tr></thead>
                <tbody>
                  <tr><th>Fraud</th>{cell("caught", c.tp, COLORS.safe)}{cell("missed", c.fn, COLORS.high)}</tr>
                  <tr><th>Genuine</th>{cell("false alarms", c.fp, COLORS.suspicious)}{cell("correctly passed", c.tn, COLORS.muted)}</tr>
                </tbody>
              </table>
            );
          })()}
        </Panel>
        <Panel title="Recall by fraud type" aside="Where it still misses">
          <ul className="space-y-4">{m.scenarios.map((s) => (
            <li key={s.scenario}>
              <div className="flex justify-between text-sm"><span className="capitalize">{label(s.scenario)}</span><span className="text-mute">{Math.round(s.recall * 100)}% of {s.cases}</span></div>
              <div className="mt-1 h-2.5 rounded-full bg-line"><div className="h-full rounded-full" style={{ width: `${s.recall * 100}%`, background: s.recall >= 0.8 ? COLORS.safe : COLORS.suspicious }} /></div>
            </li>
          ))}</ul>
        </Panel>
        <Panel title="Precision against recall" aside="Test period">
          <ResponsiveContainer height={240}>
            <LineChart data={m.pr_curve}>
              <CartesianGrid stroke={COLORS.line} />
              <XAxis dataKey="recall" type="number" domain={[0, 1]} {...axis} />
              <YAxis domain={[0, 1]} width={32} {...axis} />
              <Tooltip contentStyle={tip} />
              <Line dataKey="precision" stroke={COLORS.accent} strokeWidth={3} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </Panel>
        <Panel title="What the model relies on" aside="Share of XGBoost gain">
          <ResponsiveContainer height={300}>
            <BarChart data={m.importance.map((d) => ({ name: label(d.feature), share: d.share }))} layout="vertical">
              <XAxis type="number" hide />
              <YAxis type="category" dataKey="name" width={150} {...axis} />
              <Tooltip contentStyle={tip} cursor={{ fill: "#ffffff0d" }} />
              <Bar dataKey="share" fill={COLORS.accent} radius={6} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </Panel>
        <Panel title="Fraud rate by hour" aside="% of payments, IST">
          <ResponsiveContainer height={300}>
            <BarChart data={m.fraud_by_hour}>
              <CartesianGrid stroke={COLORS.line} vertical={false} />
              <XAxis dataKey="hour" {...axis} />
              <YAxis width={32} {...axis} />
              <Tooltip contentStyle={tip} cursor={{ fill: "#ffffff0d" }} />
              <Bar dataKey="rate" fill={COLORS.suspicious} radius={[4, 4, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </Panel>
      </div>
      {m.gnn && (
        <Panel title="Graph neural network experiment" aside="Finding mule accounts, PR-AUC">
          <table className="w-full max-w-md text-sm"><tbody>{Object.entries(m.gnn).map(([k, v]) => <tr key={k}><td>{k}</td><td className="text-right">{v}</td></tr>)}</tbody></table>
          <p className="mt-3 max-w-2xl text-sm text-mute">The network model does not beat account features alone on this data, so it is not used in the live score. Real mule rings are likely harder to see from one account, which is the next thing to test.</p>
        </Panel>
      )}
    </div>
  );
}
