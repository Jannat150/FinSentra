"use client";
import india from "@svg-maps/india";
import { useState } from "react";
import { COLORS } from "@/lib/api";

export type City = { city: string; lat: number; lon: number; payments: number; flagged: number; high: number; rate: number };
const merc = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));
// fit city coordinates to the map's viewBox (India spans about 68.1–97.4°E, 6.75–37.1°N)
const x = (lon: number) => ((lon - 68.1) / (97.4 - 68.1)) * 612;
const y = (lat: number) => ((merc(37.1) - merc(lat)) / (merc(37.1) - merc(6.75))) * 696;

export default function IndiaMap({ cities }: { cities: City[] }) {
  const [pick, setPick] = useState("");
  const ranked = [...cities].sort((a, b) => b.rate - a.rate);
  const color = (c: City) => { const i = ranked.findIndex((r) => r.city === c.city); return i < 3 ? COLORS.high : i < 6 ? COLORS.suspicious : COLORS.safe; };
  const shown = cities.find((c) => c.city === pick) ?? ranked[0];
  const hub = cities.find((c) => c.city === ranked[0]?.city);
  return (
    <div className="relative min-h-[520px] flex-1">
      <svg viewBox="-20 -10 652 716" className="mx-auto h-full w-full" role="img" aria-label="Flagged payment rate by city">
        <defs><pattern id="dots" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="2.3" fill="#3fa9b8" /></pattern></defs>
        {(india as any).locations.map((s: any) => <path key={s.id} d={s.path} fill="url(#dots)" stroke="#3d8d9c" strokeWidth="1.2" />)}
        {hub && ranked.slice(1, 5).map((c) => (
          <path key={c.city} fill="none" stroke={color(c)} strokeOpacity=".9" strokeWidth="2.4" strokeDasharray="5 6"
            d={`M${x(c.lon)} ${y(c.lat)} Q${(x(c.lon) + x(hub.lon)) / 2} ${Math.min(y(c.lat), y(hub.lat)) - 60} ${x(hub.lon)} ${y(hub.lat)}`} />
        ))}
        {cities.map((c) => (
          <g key={c.city} transform={`translate(${x(c.lon)} ${y(c.lat)})`} tabIndex={0} className="map-pin cursor-pointer"
            onMouseEnter={() => setPick(c.city)} onFocus={() => setPick(c.city)} aria-label={`${c.city}: ${c.rate}% flagged`}>
            <circle r="16" fill={color(c)} opacity=".18" /><circle r="13" fill="none" stroke={color(c)} strokeWidth="2" className="ring" />
            <circle r="6" fill={color(c)} className="map-pin-core" />
          </g>
        ))}
      </svg>
      {shown && (
        <div className="absolute bottom-2 left-2 rounded-lg border border-line bg-ink/90 px-3 py-2 text-xs shadow-lg backdrop-blur-sm">
          <b className="text-sm">{shown.city}</b>
          <div style={{ color: color(shown) }}>{shown.rate}% of payments flagged</div>
          <div className="text-mute">{shown.flagged} of {shown.payments.toLocaleString("en-IN")}, {shown.high} high risk</div>
        </div>
      )}
      <div className="absolute right-2 top-2 space-y-1 rounded-lg border border-line/70 bg-ink/85 px-3 py-2 text-xs text-mute shadow-lg backdrop-blur-sm">
        {[["Top 3 cities", COLORS.high], ["Next 3", COLORS.suspicious], ["Lowest", COLORS.safe]].map(([l, c]) => (
          <div key={l} className="flex items-center gap-2"><span className="size-2.5 rounded-full" style={{ background: c }} />{l}</div>
        ))}
      </div>
    </div>
  );
}
