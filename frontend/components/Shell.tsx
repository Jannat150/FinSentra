"use client";
import { Activity, Bell, LogOut, ScrollText, Upload, FlaskConical, FolderSearch, LayoutDashboard, Search, Share2, ShieldCheck, Sparkles, Zap } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { call, useApi } from "@/lib/api";

const LINKS = [
  ["/", "Overview", LayoutDashboard], ["/alerts", "Cases", FolderSearch], ["/transactions", "Live monitor", Activity],
  ["/network", "Money trail", Share2], ["/simulate", "Try a payment", Zap], ["/model", "Model lab", FlaskConical],
  ["/batch", "Batch scoring", Upload], ["/audit", "Audit log", ScrollText],
] as const;

export default function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return path === "/login" ? <>{children}</> : <Frame>{children}</Frame>;
}

function Frame({ children }: { children: React.ReactNode }) {
  const path = usePathname(), router = useRouter();
  const [q, setQ] = useState("");
  const me = useApi<{ name: string; role: string }>("/me").data;
  const { data, error } = useApi<{ open_alerts: number; spotlight: { alert: { txn_id: string } } | null }>("/overview", 8000);
  const open = data?.open_alerts;
  return (
    <div className="mx-auto flex max-w-[1680px] flex-col lg:flex-row">
      <aside className="flex shrink-0 flex-col border-line p-3 lg:sticky lg:top-0 lg:h-screen lg:w-56 lg:border-r">
        <Link href="/" className="flex items-center gap-2 px-2 py-2 text-xl font-bold"><ShieldCheck className="shrink-0 text-accent" size={26} />
          <span className="tracking-wider">FINSENTRA<span className="block text-[10px] font-medium text-mute">FINANCIAL INTELLIGENCE</span></span></Link>
        <nav className="mt-2 flex gap-1 overflow-x-auto lg:mt-5 lg:flex-col">
          {LINKS.filter(([href]) => href !== "/audit" || me?.role === "admin").map(([href, label, Icon]) => (
            <Link key={href} href={href} aria-current={path === href ? "page" : undefined}
              className={`flex items-center gap-3 whitespace-nowrap rounded-lg border px-3 py-2.5 text-sm ${path === href ? "border-accent/40 bg-accent/15 font-semibold" : "border-transparent text-mute hover:text-text"}`}>
              <Icon size={17} />{label}
              {href === "/alerts" && !!open && <span className="ml-auto rounded-full bg-accent/20 px-2 text-xs text-accent">{open}</span>}
            </Link>
          ))}
        </nav>
        <div className="panel mt-auto hidden lg:block">
          <div className="flex items-center gap-2 text-sm font-semibold"><Sparkles size={18} className="text-accent" />AI copilot</div>
          <p className="mt-2 text-xs text-mute">Summarises a case and suggests what to check next.</p>
          <Link className="btn primary mt-3" href={data?.spotlight ? `/alerts?id=${data.spotlight.alert.txn_id}` : "/alerts"}>Open top case</Link>
        </div>
      </aside>
      <div className="min-w-0 flex-1 p-3 sm:p-5">
        <header className="mb-4 flex flex-wrap items-center gap-3">
          <div className="mr-auto">
            <p className={`text-[11px] font-semibold ${error ? "text-high" : "text-accent"}`}>● {error ? "SYSTEM OFFLINE" : "SYSTEM ONLINE"}</p>
            <h1 className="text-2xl font-bold">{LINKS.find(([h]) => h === path)?.[1].replace("Overview", "Risk Overview")}</h1>
            <p className="text-xs text-mute">LIVE TRANSACTION MONITORING · DEMO DATA</p>
          </div>
          <form className="relative w-full sm:w-80" onSubmit={(e) => { e.preventDefault(); router.push(`/alerts?q=${encodeURIComponent(q)}`); }}>
            <Search size={15} className="absolute left-3 top-3 text-mute" />
            <input aria-label="Search cases" placeholder="Search account or transaction ID" value={q} onChange={(e) => setQ(e.target.value)} style={{ paddingLeft: 34, fontSize: 13 }} />
          </form>
          <Link href="/alerts" aria-label={`${open ?? 0} open cases`} className="relative rounded-lg border border-line p-2.5">
            <Bell size={17} />{!!open && <span className="absolute -right-1 -top-1 size-2.5 rounded-full bg-high" />}
          </Link>
          <div className="flex items-center gap-2">
            <span className="grid size-9 place-items-center rounded-full bg-accent/20 font-semibold uppercase text-accent">{me?.name[0]}</span>
            <span className="text-xs capitalize"><b className="block text-sm">{me?.name}</b>{me?.role}</span>
            <button aria-label="Sign out" className="btn" onClick={async () => { await call("/logout", "POST"); location.href = "/login"; }}><LogOut size={15} /></button>
          </div>
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
}
