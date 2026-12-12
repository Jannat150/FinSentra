"use client";
import { useCallback, useEffect, useState } from "react";

export type Band = "safe" | "suspicious" | "high";
export type Txn = { txn_id: string; ts: number; payer: string; payee: string; amount: number; city: string; score: number; band: Band };
export type Reason = { feature: string; text: string; impact: number };
export type Network = {
  nodes: { id: string; focus: boolean; risk: number }[];
  edges: { source: string; target: string; amount: number; count: number; score: number }[];
};
export type Alert = Txn & {
  channel: string; reasons: Reason[]; status: string; notes: { at: number; text: string }[];
  components: { classifier: number; anomaly: number; network: number };
};

export const COLORS = { safe: "#47d6b0", suspicious: "#f6c76b", high: "#ff7979", accent: "#47d6b0", muted: "#8295ad", line: "#25344d", blue: "#6ea8fe", purple: "#a99bf5" };
export const bandOf = (s: number): Band => (s >= 75 ? "high" : s >= 40 ? "suspicious" : "safe");
export const inr = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");
export const when = (ts: number) =>
  new Date(ts * 1000).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" });

export async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch("/api" + path, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  if (res.status === 401 && location.pathname !== "/login") location.href = "/login";
  if (!res.ok) throw new Error(`Request failed (${res.status})`);
  return res.json();
}

export function useApi<T>(path: string | null, every = 0) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const load = useCallback(() => {
    if (path) call<T>(path).then((d) => { setData(d); setError(""); }).catch((e) => setError(e.message));
  }, [path]);
  useEffect(() => {
    load();
    if (!every) return;
    const id = setInterval(load, every);
    return () => clearInterval(id);
  }, [load, every]);
  return { data, error, reload: load };
}
