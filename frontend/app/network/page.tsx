"use client";
import { useState } from "react";
import NetworkGraph from "@/components/NetworkGraph";
import { Panel, Waiting } from "@/components/ui";
import { Alert, Network, inr, useApi } from "@/lib/api";

export default function Trail() {
  const alerts = useApi<Alert[]>("/alerts?limit=200");
  const [picked, setPicked] = useState("");
  const list = alerts.data ?? [];
  const id = picked || list[0]?.txn_id;
  const detail = useApi<Alert & { network: Network }>(id ? `/alerts/${id}` : null);
  if (!alerts.data) return <Waiting error={alerts.error} />;
  const seen = new Set<string>();
  const receivers = list.filter((a) => !seen.has(a.payee) && seen.add(a.payee));
  return (
    <Panel title="Money trail explorer" aside="Arrows point the way money moved">
      <label className="block max-w-md text-xs text-mute">Receiving account
        <select value={id} onChange={(e) => setPicked(e.target.value)}>
          {receivers.map((a) => <option key={a.txn_id} value={a.txn_id}>{a.payee} (score {a.score}, {inr(a.amount)})</option>)}
        </select>
      </label>
      {detail.data ? <NetworkGraph network={detail.data.network} height={620} /> : <p className="mt-4 text-sm text-mute">{detail.error || "Loading network…"}</p>}
    </Panel>
  );
}
