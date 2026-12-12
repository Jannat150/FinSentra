"use client";
import { Panel, Waiting } from "@/components/ui";
import { useApi, when } from "@/lib/api";

type Row = { id: number; at: number; user: string; action: string; target: string; detail: string };

export default function Audit() {
  const { data, error } = useApi<Row[]>("/audit", 5000);
  if (!data) return <Waiting error={error.includes("403") ? "Only an admin can read the audit log." : error} />;
  return (
    <Panel title="Who did what" aside="Latest 200 events">
      <div className="overflow-x-auto"><table className="w-full text-sm">
        <thead><tr><th>Time</th><th>User</th><th>Action</th><th>Target</th><th>Detail</th></tr></thead>
        <tbody>{data.map((r) => <tr key={r.id}><td>{when(r.at)}</td><td>{r.user}</td><td>{r.action}</td><td>{r.target}</td><td>{r.detail}</td></tr>)}</tbody>
      </table></div>
    </Panel>
  );
}
