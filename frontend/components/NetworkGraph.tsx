"use client";
import { Background, Controls, MarkerType, ReactFlow } from "@xyflow/react";
import { useMemo } from "react";
import { COLORS, Network, bandOf, inr } from "@/lib/api";

/** Lays accounts out left-to-right in the direction money moved: senders → focus → onward. */
export default function NetworkGraph({ network, height = 420 }: { network: Network; height?: number }) {
  const { nodes, edges } = useMemo(() => {
    const focus = network.nodes.find((n) => n.focus)?.id ?? "";
    const level = new Map<string, number>([[focus, 0]]);
    for (let pass = 0; pass < 3; pass++)
      network.edges.forEach((e) => {
        if (level.has(e.target) && !level.has(e.source)) level.set(e.source, level.get(e.target)! - 1);
        if (level.has(e.source) && !level.has(e.target)) level.set(e.target, level.get(e.source)! + 1);
      });
    const columns = new Map<number, string[]>();
    network.nodes.forEach((n) => {
      const l = level.get(n.id) ?? -1;
      columns.set(l, [...(columns.get(l) ?? []), n.id]);
    });
    const nodes = network.nodes.map((n) => {
      const l = level.get(n.id) ?? -1, col = columns.get(l)!;
      const color = n.risk >= 40 ? COLORS[bandOf(n.risk)] : COLORS.accent;
      return {
        id: n.id,
        position: { x: l * 260, y: (col.indexOf(n.id) - (col.length - 1) / 2) * 56 },
        data: { label: n.id.replace("@upi", "") },
        sourcePosition: "right" as any, targetPosition: "left" as any,
        style: { width: 130, borderRadius: 99, fontSize: 12, fontWeight: 600, border: `2px solid ${color}`,
          background: n.focus ? color : "#141f32", color: n.focus ? "#0a1020" : "#f1f5f9",
          boxShadow: n.focus ? `0 0 0 8px ${color}33` : "none" },
      };
    });
    const edges = network.edges.map((e) => {
      const color = e.score >= 40 ? COLORS[bandOf(e.score)] : "#3a4d6e";
      return { id: `${e.source}>${e.target}`, source: e.source, target: e.target, animated: e.score >= 40,
        label: e.score >= 75 && network.edges.length < 9 ? inr(e.amount) : undefined,
        style: { stroke: color, strokeWidth: e.score >= 40 ? 2 : 1 }, markerEnd: { type: MarkerType.ArrowClosed, color } };
    });
    return { nodes, edges };
  }, [network]);

  return (
    <div style={{ height }}>
      <ReactFlow key={network.nodes.map((n) => n.id).join()} nodes={nodes} edges={edges} fitView colorMode="dark"
        nodesConnectable={false} zoomOnScroll={false} preventScrolling={false} minZoom={0.2}>
        <Background color="#25344d" gap={22} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
