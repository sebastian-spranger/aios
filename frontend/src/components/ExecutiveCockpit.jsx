import React, { useState, useEffect } from 'react';
import { ShieldCheck, Activity, DollarSign, Zap, CheckCircle2, XCircle, AlertTriangle, RefreshCw, Cpu, Layers } from 'lucide-react';
import { authFetch } from '../api.js';

export default function ExecutiveCockpit({ onNavigateTab }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionResolving, setActionResolving] = useState(null);
  const [feedbackMsg, setFeedbackMsg] = useState('');

  const fetchOverview = async () => {
    try {
      setLoading(true);
      const res = await authFetch('/api/v1/dashboard/overview');
      if (res.ok) {
        const json = await res.json();
        setData(json);
      }
    } catch (err) {
      console.error("Failed loading dashboard overview:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOverview();
  }, []);

  const handleResolveGate = async (actionId, approved) => {
    setActionResolving(actionId);
    try {
      const res = await authFetch(`/api/v1/dashboard/action-gates/${actionId}/resolve?approved=${approved}&notes=Resolved+via+Executive+Cockpit`, {
        method: 'POST'
      });
      if (res.ok) {
        setFeedbackMsg(`Action Gate ${actionId} erfolgreich ${approved ? 'genehmigt ✅' : 'abgelehnt ❌'}`);
        setTimeout(() => setFeedbackMsg(''), 4000);
        await fetchOverview();
      }
    } catch (e) {
      console.error("Failed resolving gate:", e);
    } finally {
      setActionResolving(null);
    }
  };

  if (loading && !data) {
    return (
      <div className="flex flex-col items-center justify-center py-24 space-y-4">
        <RefreshCw className="w-8 h-8 text-indigo-500 animate-spin" />
        <p className="text-slate-400 font-mono text-sm">Lade AIOS Executive Cockpit & Telemetrie...</p>
      </div>
    );
  }

  const system = data?.system || {};
  const ledger = data?.token_ledger?.summary || {};
  const tierBreakdown = data?.token_ledger?.tier_breakdown || [];
  const pendingGates = data?.action_gates?.pending || [];
  const recentGates = data?.action_gates?.recent || [];
  const topRules = data?.knowledge?.top_rules || [];
  const healthScore = system.health_score ?? 100;

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-slate-900/60 p-6 rounded-2xl border border-slate-800 backdrop-blur-sm">
        <div>
          <div className="flex items-center space-x-3">
            <h1 className="text-2xl font-extrabold text-white tracking-tight">AIOS Executive Cockpit</h1>
            <span className="px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 font-mono text-xs border border-emerald-500/20 flex items-center gap-1.5 font-semibold">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
              {system.aios_mode || 'RUNNING'}
            </span>
            <span className="px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 font-mono text-xs border border-indigo-500/20">
              v{system.version || '0.2.0'}
            </span>
          </div>
          <p className="text-slate-400 text-sm mt-1">
            Zentrale Telemetrie, Token-Budget-Kontrolle, Human-in-the-Loop Freigaben und Systemgesundheit.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchOverview}
            disabled={loading}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold border border-slate-700 transition shadow-sm"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Telemetrie aktualisieren
          </button>
        </div>
      </div>

      {feedbackMsg && (
        <div className="p-4 rounded-xl bg-indigo-900/40 border border-indigo-500/40 text-indigo-200 text-sm flex items-center gap-3 animate-slideDown">
          <CheckCircle2 className="w-5 h-5 text-indigo-400" />
          <span>{feedbackMsg}</span>
        </div>
      )}

      {/* Top 4 KPI Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* Health Score */}
        <div className="bg-slate-900/80 p-5 rounded-2xl border border-slate-800 shadow-lg relative overflow-hidden flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-slate-400">System Health</span>
            <Activity className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold text-white tracking-tight">{healthScore}</span>
            <span className="text-sm font-bold text-emerald-400">/ 100</span>
          </div>
          <div className="mt-3 w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-500 ${
                healthScore >= 90 ? 'bg-emerald-500' : healthScore >= 70 ? 'bg-amber-500' : 'bg-red-500'
              }`}
              style={{ width: `${healthScore}%` }}
            ></div>
          </div>
          <span className="text-[11px] text-slate-500 mt-2">ADR-001 Deterministic Health Score</span>
        </div>

        {/* 30-Day Spend */}
        <div className="bg-slate-900/80 p-5 rounded-2xl border border-slate-800 shadow-lg flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-slate-400">30-Tage Ausgaben</span>
            <DollarSign className="w-4 h-4 text-indigo-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold text-white tracking-tight">
              ${(ledger.total_cost_usd || 0).toFixed(4)}
            </span>
            <span className="text-xs text-slate-400">/ $20 Budget</span>
          </div>
          <div className="mt-3 w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
            <div
              className="h-full bg-indigo-500 rounded-full"
              style={{ width: `${Math.min(100, ((ledger.total_cost_usd || 0) / 20) * 100)}%` }}
            ></div>
          </div>
          <span className="text-[11px] text-slate-500 mt-2">Max. monatlicher Token-Cap</span>
        </div>

        {/* Total Autonomous Runs */}
        <div className="bg-slate-900/80 p-5 rounded-2xl border border-slate-800 shadow-lg flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-slate-400">Workflow Durchläufe</span>
            <Cpu className="w-4 h-4 text-purple-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold text-white tracking-tight">
              {ledger.total_runs || 0}
            </span>
            <span className="text-xs text-purple-400 font-semibold">Ausführungen</span>
          </div>
          <span className="text-[11px] text-slate-500 mt-auto pt-4">Dual-Engine Statechart Ausführungen</span>
        </div>

        {/* Pending Action Gates */}
        <div className={`p-5 rounded-2xl border shadow-lg flex flex-col justify-between transition-all ${
          pendingGates.length > 0
            ? 'bg-amber-950/20 border-amber-500/40 ring-1 ring-amber-500/20'
            : 'bg-slate-900/80 border-slate-800'
        }`}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-slate-400">Offene Action Gates</span>
            <AlertTriangle className={`w-4 h-4 ${pendingGates.length > 0 ? 'text-amber-400 animate-bounce' : 'text-slate-500'}`} />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold text-white tracking-tight">{pendingGates.length}</span>
            <span className="text-xs text-amber-400 font-semibold">Human-in-the-Loop</span>
          </div>
          <span className="text-[11px] text-slate-500 mt-auto pt-4">ADR-003 Sicherheits-Schranken</span>
        </div>
      </div>

      {/* Main Grid: Action Gates Stream & Token Tier Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left 2 Cols: Action Gates Approval Stream */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-4 mb-4">
              <div>
                <h2 className="text-lg font-bold text-white flex items-center gap-2">
                  <ShieldCheck className="w-5 h-5 text-indigo-400" />
                  Human-in-the-Loop Freigaben (Action Gates)
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  Kritische Aktionen (z.B. Git Merge auf Main, externe Deployments, Budget) erfordern Gründer-Zustimmung.
                </p>
              </div>
              <span className="text-xs font-mono px-2.5 py-1 rounded-lg bg-slate-800 text-slate-300 border border-slate-700">
                {pendingGates.length} anstehend
              </span>
            </div>

            {pendingGates.length === 0 ? (
              <div className="py-10 text-center text-slate-500 text-sm flex flex-col items-center gap-2">
                <CheckCircle2 className="w-8 h-8 text-emerald-500/60" />
                <span>Keine offenen Action Gates. Alle Workflows laufen autonom & sicher.</span>
              </div>
            ) : (
              <div className="space-y-3">
                {pendingGates.map((gate) => (
                  <div
                    key={gate.id}
                    className="p-4 rounded-xl bg-slate-950/70 border border-amber-500/30 hover:border-amber-500/60 transition flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-sm"
                  >
                    <div className="space-y-1 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-mono text-[10px] uppercase font-bold border border-amber-500/30">
                          {gate.action_type}
                        </span>
                        <span className="text-xs text-slate-400 font-mono">ID: {gate.id.slice(0, 8)}...</span>
                      </div>
                      <p className="text-sm font-semibold text-slate-200">{gate.description}</p>
                      {gate.context_payload && (
                        <pre className="text-[11px] font-mono text-slate-400 bg-slate-900 p-2 rounded border border-slate-800 overflow-x-auto max-h-20">
                          {typeof gate.context_payload === 'string' ? gate.context_payload : JSON.stringify(gate.context_payload, null, 2)}
                        </pre>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleResolveGate(gate.id, true)}
                        disabled={actionResolving === gate.id}
                        className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs transition shadow-md shadow-emerald-600/20 flex items-center gap-1.5 disabled:opacity-50"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        Genehmigen
                      </button>
                      <button
                        onClick={() => handleResolveGate(gate.id, false)}
                        disabled={actionResolving === gate.id}
                        className="px-3 py-1.5 rounded-lg bg-red-900/40 hover:bg-red-800/60 text-red-200 font-semibold text-xs border border-red-700/50 transition flex items-center gap-1.5 disabled:opacity-50"
                      >
                        <XCircle className="w-3.5 h-3.5" />
                        Ablehnen
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Quick Actions Bar */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <button
              onClick={() => onNavigateTab && onNavigateTab('agents')}
              className="p-4 rounded-xl bg-gradient-to-br from-indigo-900/40 to-slate-900 border border-indigo-500/30 hover:border-indigo-500/60 transition text-left group"
            >
              <div className="flex items-center justify-between">
                <Cpu className="w-5 h-5 text-indigo-400 group-hover:scale-110 transition-transform" />
                <span className="text-xs text-indigo-400 font-mono font-bold">Öffnen →</span>
              </div>
              <h3 className="font-bold text-white text-sm mt-2">🤖 Agents Studio</h3>
              <p className="text-xs text-slate-400 mt-0.5">Autonome Entwickler-Tasks & DAGs ausführen</p>
            </button>

            <button
              onClick={() => onNavigateTab && onNavigateTab('governance')}
              className="p-4 rounded-xl bg-gradient-to-br from-purple-900/40 to-slate-900 border border-purple-500/30 hover:border-purple-500/60 transition text-left group"
            >
              <div className="flex items-center justify-between">
                <Layers className="w-5 h-5 text-purple-400 group-hover:scale-110 transition-transform" />
                <span className="text-xs text-purple-400 font-mono font-bold">Öffnen →</span>
              </div>
              <h3 className="font-bold text-white text-sm mt-2">📑 Projektmanagement</h3>
              <p className="text-xs text-slate-400 mt-0.5">Roadmap, ADRs & Constitution lesen</p>
            </button>

            <button
              onClick={() => onNavigateTab && onNavigateTab('knowledge')}
              className="p-4 rounded-xl bg-gradient-to-br from-emerald-900/40 to-slate-900 border border-emerald-500/30 hover:border-emerald-500/60 transition text-left group"
            >
              <div className="flex items-center justify-between">
                <Zap className="w-5 h-5 text-emerald-400 group-hover:scale-110 transition-transform" />
                <span className="text-xs text-emerald-400 font-mono font-bold">Öffnen →</span>
              </div>
              <h3 className="font-bold text-white text-sm mt-2">🧠 Knowledge Engine</h3>
              <p className="text-xs text-slate-400 mt-0.5">C1 → C2 → C3 Wissensregeln & Graphen</p>
            </button>
          </div>
        </div>

        {/* Right 1 Col: Model Tier Distribution & Top Knowledge Rules */}
        <div className="space-y-6">
          {/* Tier Breakdown */}
          <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-6 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-white flex items-center gap-2">
              <Zap className="w-4 h-4 text-amber-400" />
              Routing & Tier Verteilung
            </h3>
            <p className="text-xs text-slate-400">
              ADR-001 Kosteneffizienz: Bevorzugung von Tier 0 (deterministisch) und Tier 1 (Flash).
            </p>

            <div className="space-y-3 pt-2">
              {[
                { tier: 0, label: 'Tier 0: Deterministisch (AST / Script)', color: 'bg-emerald-500', cost: '$0.0000' },
                { tier: 1, label: 'Tier 1: DeepSeek Chat / Flash', color: 'bg-indigo-500', cost: 'Ultra-Lean' },
                { tier: 2, label: 'Tier 2: DeepSeek Reasoner Pro', color: 'bg-purple-500', cost: 'Optimiert' },
                { tier: 3, label: 'Tier 3: Gemini 2.5 Pro Strategic', color: 'bg-amber-500', cost: 'High-Reasoning' },
              ].map((t) => {
                const match = tierBreakdown.find((b) => b.tier === t.tier);
                const runs = match ? match.runs : 0;
                const cost = match ? match.cost_usd : 0;
                return (
                  <div key={t.tier} className="space-y-1">
                    <div className="flex justify-between text-xs font-mono">
                      <span className="text-slate-300">{t.label}</span>
                      <span className="text-slate-400 font-bold">{runs} Runs (${cost.toFixed(4)})</span>
                    </div>
                    <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                      <div
                        className={`h-full ${t.color} rounded-full`}
                        style={{ width: `${ledger.total_runs > 0 ? (runs / ledger.total_runs) * 100 : t.tier === 0 ? 100 : 0}%` }}
                      ></div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Top Rules */}
          <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-6 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-white flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-indigo-400" />
              Aktive Heuristische Regeln (C3 Laws)
            </h3>
            <div className="space-y-2">
              {topRules.length === 0 ? (
                <p className="text-xs text-slate-500">Keine Regeln registriert.</p>
              ) : (
                topRules.slice(0, 4).map((r) => (
                  <div key={r.id} className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800 text-xs flex justify-between items-center">
                    <span className="text-slate-200 font-medium truncate max-w-[180px]">{r.title}</span>
                    <span className={`px-1.5 py-0.5 rounded font-mono text-[10px] font-bold ${
                      r.confidence_level === 'C3_LAW'
                        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                        : 'bg-indigo-500/20 text-indigo-300 border border-indigo-500/30'
                    }`}>
                      {r.confidence_level}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
