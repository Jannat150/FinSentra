"use client";
import { Band, COLORS, bandOf } from "@/lib/api";

export const Panel = ({ title, aside, className = "", children }: { title?: string; aside?: React.ReactNode; className?: string; children: React.ReactNode }) => (
  <section className={`panel ${className}`}>
    {title && (
      <div className="mb-4 flex items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold">{title}</h2>
        <div className="text-xs text-mute">{aside}</div>
      </div>
    )}
    {children}
  </section>
);

export const Pill = ({ band, score }: { band: Band; score: number }) => (
  <span className="inline-block min-w-11 rounded-full px-2.5 py-0.5 text-center text-sm font-bold text-ink" style={{ background: COLORS[band] }} title={`${band} risk`}>
    {score}
  </span>
);

export function Dial({ score, size = 180 }: { score: number; size?: number }) {
  const band = bandOf(score), arc = 2 * Math.PI * 80 * 0.75;
  return (
    <svg width={size} height={size} viewBox="0 0 200 200" role="img" aria-label={`Risk score ${score} of 100, ${band}`}>
      <g transform="rotate(135 100 100)" fill="none" strokeWidth="18" strokeLinecap="round">
        <circle cx="100" cy="100" r="80" stroke={COLORS.line} strokeDasharray={`${arc} 999`} />
        <circle cx="100" cy="100" r="80" stroke={COLORS[band]} strokeDasharray={`${Math.max((arc * score) / 100, 1)} 999`} style={{ transition: "stroke-dasharray .5s, stroke .5s" }} />
      </g>
      <text x="100" y="112" textAnchor="middle" className="display" fontSize="62" fontWeight="800" fill="#f1f5f9">{score}</text>
      <text x="100" y="178" textAnchor="middle" fontSize="18" fill={COLORS[band]}>{band === "high" ? "High risk" : band === "suspicious" ? "Suspicious" : "Safe"}</text>
    </svg>
  );
}

export const Reasons = ({ items }: { items: { text: string; impact: number }[] }) => {
  const max = Math.max(...items.map((r) => r.impact), 1);
  return items.length ? (
    <ul className="space-y-3">
      {items.map((r) => (
        <li key={r.text}>
          <div className="text-sm">{r.text}</div>
          <div className="mt-1 h-1.5 rounded-full bg-line"><div className="h-full rounded-full bg-accent" style={{ width: `${(r.impact / max) * 100}%` }} /></div>
        </li>
      ))}
    </ul>
  ) : <p className="text-sm text-mute">No signal is pushing the risk up.</p>;
};

export const Waiting = ({ error }: { error?: string }) => (
  <div className="panel text-mute">{error ? `Cannot reach the API. Start the backend on port 8000, then refresh. ${error}` : "Loading transactions…"}</div>
);
