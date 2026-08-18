"use client";

import {
  AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid
} from "recharts";

interface DailyCost { day: string; cost_usd: number; runs: number; }

export default function CostChart({ data }: { data: DailyCost[] }) {
  if (!data || data.length === 0) return (
    <div className="empty">No cost data for the last 7 days.</div>
  );

  const formatted = data.map(d => ({
    ...d,
    label: d.day.slice(5),
    cost: +d.cost_usd.toFixed(4),
  }));

  return (
    <ResponsiveContainer width="100%" height={160}>
      <AreaChart data={formatted} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
        <defs>
          <linearGradient id="costGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%"  stopColor="#6366f1" stopOpacity={0.35} />
            <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" vertical={false} />
        <XAxis dataKey="label" tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
        <Tooltip
          contentStyle={{ background: "#0f1729", border: "1px solid #1e2d4a", borderRadius: 8, fontSize: 12 }}
          labelStyle={{ color: "#94a3b8" }}
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          formatter={(v: any) => [`$${Number(v ?? 0).toFixed(5)}`, "Cost"] as [string, string]}
        />
        <Area
          type="monotone" dataKey="cost"
          stroke="#6366f1" strokeWidth={2}
          fill="url(#costGrad)"
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
