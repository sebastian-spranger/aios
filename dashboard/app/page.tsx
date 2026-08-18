"use client";

import "./globals.css";
import { useState, useEffect, useCallback } from "react";
import {
  Activity, Brain, Shield, Zap, Database, GitBranch,
  RefreshCw, TrendingUp, AlertCircle, CheckCircle
} from "lucide-react";
import HealthRing from "./components/HealthRing";
import CostChart from "./components/CostChart";
import ActionGateTable from "./components/ActionGateTable";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// ── Types ──────────────────────────────────────────────────────────────────
interface Overview {
  system: {
    aios_mode: string;
    version: string;
    health_score: number;
    audit_summary: Record<string, unknown>;
  };
  token_ledger: {
    summary: { total_cost_usd: number; total_prompt_tokens: number; total_completion_tokens: number; total_runs: number };
    tier_breakdown: { tier: number; runs: number; cost_usd: number }[];
    daily_cost: { day: string; cost_usd: number; runs: number }[];
  };
  knowledge: {
    stats: Record<string, number>;
    top_rules: { id: string; title: string; confidence_level: string; category: string; occurrences_count: number }[];
  };
  action_gates: {
    pending: unknown[];
    recent: unknown[];
  };
  decisions: unknown[];
  projects: { id: string; name: string; status: string; health_score: number; calculated_roi: number }[];
}

// ── Helpers ────────────────────────────────────────────────────────────────
const modeColor = (m: string) =>
  m === "RUNNING" ? "#22d3a5" : m === "PAUSED" ? "#fbbf24" : "#f87171";

const tierColor = (t: number) =>
  ["#6366f1", "#22d3a5", "#fbbf24", "#f87171"][t] ?? "#64748b";

const confBadge = (c: string) =>
  c === "C3_LAW" ? "badge-c3" : c === "C2_VALIDATED" ? "badge-c2" : "badge-c1";

// ── Main Page ──────────────────────────────────────────────────────────────
export default function Home() {
  const [data, setData] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<Date | null>(null);

  const fetchData = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/v1/dashboard/overview`, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setData(await res.json());
      setLastRefresh(new Date());
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 15_000); // auto-refresh every 15s
    return () => clearInterval(interval);
  }, [fetchData]);

  const totalKnowledge = data
    ? Object.values(data.knowledge.stats).reduce((a, b) => a + b, 0)
    : 0;
  const maxTierRuns = data
    ? Math.max(...data.token_ledger.tier_breakdown.map((t) => t.runs), 1)
    : 1;

  return (
    <div className="shell">
      {/* ── Sidebar ─────────────────────────────────────────────────────── */}
      <aside className="sidebar">
        <div className="logo">
          <div className="logo-mark">A</div>
          <div>
            <div className="logo-text">AIOS</div>
            <div className="logo-sub">v{data?.system?.version ?? "…"}</div>
          </div>
        </div>

        <div className="nav-section-label">Overview</div>
        <button className="nav-item active"><Activity size={15} /> Executive Dashboard</button>
        <button className="nav-item"><Brain size={15} /> Knowledge Base</button>
        <button className="nav-item"><Shield size={15} /> Action Gates</button>
        <button className="nav-item"><TrendingUp size={15} /> Projects</button>

        <div className="nav-section-label">System</div>
        <button className="nav-item"><Zap size={15} /> Token Ledger</button>
        <button className="nav-item"><Database size={15} /> Evolution Log</button>
        <button className="nav-item"><GitBranch size={15} /> Git Branches</button>

        <div className="sidebar-footer">
          <div style={{ fontSize: 10, color: "var(--text-dim)", marginBottom: 8 }}>System Mode</div>
          <div className={`mode-badge mode-${data?.system?.aios_mode ?? "RUNNING"}`}>
            <span className="pulse" />
            {data?.system?.aios_mode ?? "CONNECTING…"}
          </div>
          {lastRefresh && (
            <div style={{ fontSize: 10, color: "var(--text-dim)", marginTop: 10 }}>
              Refreshed {lastRefresh.toLocaleTimeString()}
            </div>
          )}
        </div>
      </aside>

      {/* ── Main ────────────────────────────────────────────────────────── */}
      <main className="main">
        {/* Header */}
        <div className="page-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <div>
            <h1 className="page-title">Executive Dashboard</h1>
            <p className="page-subtitle">AIOS Personal AI Operating System — Live Health, Costs & Approvals</p>
          </div>
          <button className="refresh-btn" onClick={fetchData}>
            <RefreshCw size={13} />
            Refresh
          </button>
        </div>

        {/* Error banner */}
        {error && (
          <div style={{
            background: "rgba(248,113,113,.1)", border: "1px solid rgba(248,113,113,.35)",
            borderRadius: 10, padding: "12px 18px", marginBottom: 20,
            display: "flex", alignItems: "center", gap: 10, fontSize: 13, color: "#f87171"
          }}>
            <AlertCircle size={16} />
            Backend unreachable: {error} — start with <code style={{ fontFamily: "monospace", background: "rgba(255,255,255,.06)", padding: "1px 6px", borderRadius: 4 }}>uvicorn app.main:app --reload</code>
          </div>
        )}

        {loading && !data ? (
          <div className="spinner-wrap"><div className="spinner" /></div>
        ) : (
          <>
            {/* ── KPI Row ──────────────────────────────────────────────── */}
            <div className="kpi-grid">
              <div className="kpi-card" style={{ "--glow-color": "#6366f1" } as React.CSSProperties}>
                <div className="kpi-label">Health Score</div>
                <div className="kpi-value" style={{ color: data?.system?.health_score && data.system.health_score >= 90 ? "#22d3a5" : "#fbbf24" }}>
                  {data?.system?.health_score ?? "—"}
                </div>
                <div className="kpi-sub">/ 100 global</div>
                <div className="kpi-icon">❤️</div>
              </div>

              <div className="kpi-card" style={{ "--glow-color": "#22d3a5" } as React.CSSProperties}>
                <div className="kpi-label">Total Cost (30d)</div>
                <div className="kpi-value" style={{ color: "#22d3a5", fontSize: 26 }}>
                  ${(data?.token_ledger?.summary?.total_cost_usd ?? 0).toFixed(4)}
                </div>
                <div className="kpi-sub">{data?.token_ledger?.summary?.total_runs ?? 0} invocations</div>
                <div className="kpi-icon">💰</div>
              </div>

              <div className="kpi-card" style={{ "--glow-color": "#38bdf8" } as React.CSSProperties}>
                <div className="kpi-label">Knowledge Rules</div>
                <div className="kpi-value" style={{ color: "#38bdf8" }}>{totalKnowledge}</div>
                <div className="kpi-sub">
                  {data?.knowledge?.stats?.C3_LAW ?? 0} laws · {data?.knowledge?.stats?.C2_VALIDATED ?? 0} validated
                </div>
                <div className="kpi-icon">🧠</div>
              </div>

              <div className="kpi-card" style={{ "--glow-color": "#fbbf24" } as React.CSSProperties}>
                <div className="kpi-label">Pending Gates</div>
                <div className="kpi-value" style={{ color: (data?.action_gates?.pending?.length ?? 0) > 0 ? "#fbbf24" : "#22d3a5" }}>
                  {data?.action_gates?.pending?.length ?? 0}
                </div>
                <div className="kpi-sub">Approvals required</div>
                <div className="kpi-icon">🚨</div>
              </div>
            </div>

            {/* ── Row 2: Health Ring + Cost Chart ───────────────────────── */}
            <div className="two-col">
              <div className="card">
                <div className="card-title"><Activity size={14} /> System Vital Signs</div>
                <HealthRing score={data?.system?.health_score ?? 0} size={110} />
                <div style={{ marginTop: 20, display: "flex", flexDirection: "column", gap: 10 }}>
                  {[
                    { label: "System Mode", value: data?.system?.aios_mode ?? "—", color: modeColor(data?.system?.aios_mode ?? "") },
                    { label: "Pending Approvals", value: String(data?.action_gates?.pending?.length ?? 0), color: (data?.action_gates?.pending?.length ?? 0) > 0 ? "#fbbf24" : "#22d3a5" },
                    { label: "Total Tokens (30d)", value: ((data?.token_ledger?.summary?.total_prompt_tokens ?? 0) + (data?.token_ledger?.summary?.total_completion_tokens ?? 0)).toLocaleString(), color: "#94a3b8" },
                  ].map(({ label, value, color }) => (
                    <div key={label} style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                      <span style={{ color: "var(--text-muted)" }}>{label}</span>
                      <span style={{ fontWeight: 600, color, fontFamily: "JetBrains Mono, monospace", fontSize: 12 }}>{value}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card">
                <div className="card-title"><TrendingUp size={14} /> Token Cost — Last 7 Days</div>
                <CostChart data={data?.token_ledger?.daily_cost ?? []} />
                <div style={{ marginTop: 16 }}>
                  {data?.token_ledger?.tier_breakdown?.map((t) => (
                    <div key={t.tier} className="tier-row">
                      <span className="tier-label">Tier {t.tier}</span>
                      <div className="tier-bar-wrap">
                        <div
                          className="tier-bar"
                          style={{ width: `${(t.runs / maxTierRuns) * 100}%`, background: tierColor(t.tier) }}
                        />
                      </div>
                      <span className="tier-count">{t.runs}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* ── Action Gate Stream ─────────────────────────────────────── */}
            <div className="one-col card">
              <div className="card-title">
                <Shield size={14} /> Human Action Gate — Approval Stream
                {(data?.action_gates?.pending?.length ?? 0) > 0 && (
                  <span style={{ marginLeft: 8, background: "rgba(248,113,113,.2)", color: "#f87171", fontSize: 10, padding: "2px 8px", borderRadius: 4, fontWeight: 700 }}>
                    {data!.action_gates.pending.length} PENDING
                  </span>
                )}
              </div>
              <ActionGateTable
                gates={(data?.action_gates?.recent ?? []) as Parameters<typeof ActionGateTable>[0]["gates"]}
                onResolved={fetchData}
              />
            </div>

            {/* ── Row 3: Knowledge Rules + Projects ─────────────────────── */}
            <div className="two-col">
              <div className="card">
                <div className="card-title"><Brain size={14} /> Top Knowledge Rules</div>
                {(data?.knowledge?.top_rules?.length ?? 0) === 0 ? (
                  <div className="empty">No rules indexed yet. Run <code>agy query</code>.</div>
                ) : (
                  <table className="tbl">
                    <thead>
                      <tr><th>Level</th><th>Title</th><th>Category</th><th>Hits</th></tr>
                    </thead>
                    <tbody>
                      {data!.knowledge.top_rules.map((r) => (
                        <tr key={r.id}>
                          <td><span className={`badge ${confBadge(r.confidence_level)}`}>{r.confidence_level}</span></td>
                          <td style={{ maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.title}</td>
                          <td className="mono">{r.category}</td>
                          <td style={{ color: "#6366f1", fontWeight: 700, fontFamily: "monospace" }}>{r.occurrences_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>

              <div className="card">
                <div className="card-title"><GitBranch size={14} /> Project Portfolio</div>
                {(data?.projects?.length ?? 0) === 0 ? (
                  <div className="empty">No projects indexed yet. Run <code>agy init</code>.</div>
                ) : (
                  <table className="tbl">
                    <thead>
                      <tr><th>Project</th><th>Status</th><th>Health</th><th>ROI</th></tr>
                    </thead>
                    <tbody>
                      {data!.projects.map((p) => (
                        <tr key={p.id}>
                          <td style={{ fontWeight: 600 }}>{p.name}</td>
                          <td>
                            <span style={{
                              fontSize: 10, fontWeight: 700, padding: "2px 7px", borderRadius: 4,
                              background: p.status === "ACTIVE" ? "rgba(34,211,165,.15)" : "rgba(100,116,139,.15)",
                              color: p.status === "ACTIVE" ? "#22d3a5" : "#64748b"
                            }}>{p.status}</span>
                          </td>
                          <td style={{ color: (p.health_score ?? 0) >= 80 ? "#22d3a5" : "#fbbf24", fontFamily: "monospace", fontWeight: 700 }}>
                            {p.health_score ?? "—"}
                          </td>
                          <td style={{ color: "#6366f1", fontFamily: "monospace" }}>
                            {p.calculated_roi?.toFixed(1) ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
