import React, { useState } from 'react';

const VERDICT_STYLES = {
  ACCELERATE: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
  DELEGATE_TO_AI: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
  MAINTAIN_24_7: 'bg-blue-500/10 text-blue-400 border-blue-500/30',
  MAINTAIN: 'bg-slate-500/10 text-slate-400 border-slate-500/30',
  PAUSE: 'bg-purple-500/10 text-purple-400 border-purple-500/30',
  ARCHIVED: 'bg-rose-500/10 text-rose-400 border-rose-500/30'
};

const STATUS_STYLES = {
  ACTIVE: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  STALLED: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  PAUSED: 'bg-purple-500/20 text-purple-300 border-purple-500/40',
  ARCHIVED: 'bg-slate-700/50 text-slate-400 border-slate-600',
  IDEA: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40'
};

export default function PortfolioMatrix({ summary, projects, onSelectProject, onUpdateStatus }) {
  const [filter, setFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('ROI'); // 'ROI' | 'HEALTH' | 'NAME'

  // Sort and filter projects
  const sortedProjects = [...projects].sort((a, b) => {
    if (sortBy === 'ROI') return (b.calculated_roi || 0) - (a.calculated_roi || 0);
    if (sortBy === 'HEALTH') return (b.health_score || 0) - (a.health_score || 0);
    return a.name.localeCompare(b.name);
  });

  const filteredProjects = sortedProjects.filter(p => {
    if (filter === 'ACTIVE' && p.status !== 'ACTIVE') return false;
    if (filter === 'PAUSED' && p.status !== 'PAUSED') return false;
    if (filter === 'ARCHIVED' && p.status !== 'ARCHIVED') return false;
    if (filter === 'DAEMONS' && !p.has_systemd_daemon) return false;
    if (searchQuery) {
      const matchName = p.name.toLowerCase().includes(searchQuery.toLowerCase());
      const matchTech = (p.tech_stack || []).some(t => t.toLowerCase().includes(searchQuery.toLowerCase()));
      return matchName || matchTech;
    }
    return true;
  });

  // Find top ROI project object
  const topProject = projects.find(p => p.name === summary.top_priority_project || p.id === summary.top_priority_id) || sortedProjects[0];

  return (
    <div className="space-y-6">
      {/* 0. Top Strategic ROI Focus Hero Banner */}
      {topProject && (
        <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-amber-500/10 via-indigo-950/40 to-slate-900 border border-amber-500/30 p-5 shadow-xl shadow-amber-950/20 backdrop-blur-xl">
          <div className="absolute -right-10 -bottom-10 w-48 h-48 bg-amber-500/10 rounded-full blur-3xl pointer-events-none"></div>
          
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 relative z-10">
            <div className="space-y-1.5 max-w-2xl">
              <div className="flex items-center space-x-2">
                <span className="flex h-2.5 w-2.5 relative">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-amber-500"></span>
                </span>
                <span className="text-xs font-bold uppercase tracking-wider text-amber-400 font-mono">
                  Primary Founder ROI Focus
                </span>
                <span className="text-xs px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 font-mono font-bold border border-amber-500/40">
                  {topProject.calculated_roi.toFixed(2)}x ROI Score
                </span>
                <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-mono border border-emerald-500/30">
                  {topProject.status}
                </span>
              </div>

              <h2 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
                <span>{topProject.name}</span>
                <span className="text-xs font-normal text-slate-400 hidden sm:inline">— {topProject.purpose || 'High leverage commercial asset'}</span>
              </h2>

              <div className="text-xs text-slate-300 flex flex-wrap items-center gap-x-4 gap-y-1 pt-1">
                {topProject.active_blocker ? (
                  <span className="text-amber-300 font-medium">
                    ⚠️ Blocker: <span className="text-slate-300 font-normal">{topProject.active_blocker}</span>
                  </span>
                ) : (
                  <span className="text-emerald-300 font-medium">
                    ✅ Status: <span className="text-slate-300 font-normal">Ready for acceleration</span>
                  </span>
                )}
                {topProject.recommended_next_action && (
                  <span className="text-indigo-300 font-medium">
                    👉 Next Step: <span className="text-slate-300 font-normal">{topProject.recommended_next_action}</span>
                  </span>
                )}
              </div>
            </div>

            <div className="flex items-center space-x-3 shrink-0">
              <button
                onClick={() => onSelectProject(topProject)}
                className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-amber-600 hover:from-amber-400 hover:to-amber-500 text-slate-950 font-bold text-xs shadow-lg shadow-amber-500/20 transition-all flex items-center space-x-1.5"
              >
                <span>⚡ Deep Dive & Unblock</span>
                <span>→</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 1. Executive KPIs Ribbon */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
        <div className="glass-panel p-4 rounded-xl relative overflow-hidden">
          <div className="text-xs font-medium text-slate-400 uppercase tracking-wider">Total Ecosystem</div>
          <div className="text-2xl font-bold text-white mt-1 font-mono">{summary.total_projects || projects.length}</div>
          <div className="text-xs text-slate-500 mt-1">Discovered Repositories</div>
          <div className="absolute right-3 top-3 text-slate-700 text-2xl">📦</div>
        </div>

        <div className="glass-panel p-4 rounded-xl relative overflow-hidden">
          <div className="text-xs font-medium text-emerald-400 uppercase tracking-wider">Active Sprints</div>
          <div className="text-2xl font-bold text-emerald-400 mt-1 font-mono">{summary.active_count || 0}</div>
          <div className="text-xs text-slate-400 mt-1">High Focus Projects</div>
          <div className="absolute right-3 top-3 text-emerald-950 text-2xl">⚡</div>
        </div>

        <div className="glass-panel p-4 rounded-xl relative overflow-hidden">
          <div className="text-xs font-medium text-blue-400 uppercase tracking-wider">24/7 Daemons</div>
          <div className="text-2xl font-bold text-blue-400 mt-1 font-mono">{summary.live_daemons_count || 0}</div>
          <div className="text-xs text-slate-400 mt-1">Oracle VM Background</div>
          <div className="absolute right-3 top-3 text-blue-950 text-2xl">🤖</div>
        </div>

        <div className="glass-panel p-4 rounded-xl relative overflow-hidden">
          <div className="text-xs font-medium text-amber-400 uppercase tracking-wider">Top ROI Project</div>
          <div className="text-sm font-semibold text-amber-200 mt-1 truncate">{summary.top_priority_project || 'No project selected'}</div>
          <div className="text-xs text-amber-400/80 mt-1 font-mono">{summary.top_priority_roi ? `${summary.top_priority_roi.toFixed(2)}x Multiplier` : '2.11x Multiplier'}</div>
          <div className="absolute right-3 top-3 text-amber-950 text-2xl">🎯</div>
        </div>

        <div className="glass-panel p-4 rounded-xl relative overflow-hidden">
          <div className="text-xs font-medium text-indigo-400 uppercase tracking-wider">AI Token Budget</div>
          <div className="text-2xl font-bold text-indigo-300 mt-1 font-mono">€{summary.estimated_monthly_spend_eur?.toFixed(2) || '2.40'}</div>
          <div className="text-xs text-slate-400 mt-1">of €{summary.monthly_budget_eur?.toFixed(2) || '20.00'} monthly limit</div>
          <div className="absolute right-3 top-3 text-indigo-950 text-2xl">💳</div>
        </div>
      </div>

      {/* 2. Controls & Filter Bar */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4 glass-panel p-3 rounded-xl">
        <div className="flex items-center space-x-2 w-full sm:w-auto overflow-x-auto">
          {['ALL', 'ACTIVE', 'DAEMONS', 'PAUSED', 'ARCHIVED'].map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                filter === f
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800'
              }`}
            >
              {f === 'DAEMONS' ? '🤖 24/7 Daemons' : f}
            </button>
          ))}
        </div>

        <div className="flex items-center space-x-3 w-full sm:w-auto">
          {/* Sorting Pill */}
          <div className="flex items-center space-x-1 bg-slate-900 p-1 rounded-lg border border-slate-800 text-xs">
            <button
              onClick={() => setSortBy('ROI')}
              className={`px-2 py-1 rounded text-xs font-medium ${sortBy === 'ROI' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30' : 'text-slate-400 hover:text-slate-200'}`}
            >
              ⚡ Top ROI
            </button>
            <button
              onClick={() => setSortBy('HEALTH')}
              className={`px-2 py-1 rounded text-xs font-medium ${sortBy === 'HEALTH' ? 'bg-indigo-600/30 text-indigo-300 font-bold' : 'text-slate-400 hover:text-slate-200'}`}
            >
              Health
            </button>
          </div>

          <div className="w-full sm:w-64">
            <input
              type="text"
              placeholder="Search projects or tech..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              className="w-full px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
            />
          </div>
        </div>
      </div>

      {/* 3. Project Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">


        {filteredProjects.map(p => {
          const verdict = p.calculated_roi >= 2.0 && p.effort_estimate_score <= 4.5
            ? 'DELEGATE_TO_AI'
            : (p.calculated_roi >= 2.0 ? 'ACCELERATE' : (p.has_systemd_daemon ? 'MAINTAIN_24_7' : p.status));

          return (
            <div
              key={p.id}
              className="glass-card p-5 rounded-xl flex flex-col justify-between transition-all duration-200"
            >
              <div>
                {/* Header: Title & Status */}
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-white text-base tracking-tight hover:text-indigo-400 cursor-pointer" onClick={() => onSelectProject(p)}>
                      {p.name}
                    </h3>
                    <p className="text-xs text-slate-400 line-clamp-2 mt-1 min-h-[32px]">
                      {p.purpose || 'No description available.'}
                    </p>
                  </div>
                  <span className={`text-[10px] uppercase font-mono px-2 py-0.5 rounded-full border ${STATUS_STYLES[p.status] || STATUS_STYLES.ACTIVE}`}>
                    {p.status}
                  </span>
                </div>

                {/* Metrics Pill Row */}
                <div className="flex items-center space-x-3 mt-3 pt-3 border-t border-slate-800">
                  <div className="flex items-baseline space-x-1">
                    <span className="text-xs text-slate-400">ROI:</span>
                    <span className="text-sm font-bold font-mono text-indigo-400">{p.calculated_roi.toFixed(2)}x</span>
                  </div>
                  <div className="flex items-baseline space-x-1">
                    <span className="text-xs text-slate-400">Health:</span>
                    <span className="text-xs font-mono text-emerald-400">{p.health_score}%</span>
                  </div>
                  {p.has_systemd_daemon && (
                    <span className="text-[10px] bg-blue-500/10 text-blue-400 border border-blue-500/20 px-1.5 py-0.5 rounded">
                      24/7 VM
                    </span>
                  )}
                </div>

                {/* Strategic Verdict Pill */}
                <div className="mt-3">
                  <span className={`text-[11px] font-medium px-2.5 py-1 rounded-md border inline-block ${VERDICT_STYLES[verdict] || VERDICT_STYLES.MAINTAIN}`}>
                    🎯 {verdict.replace(/_/g, ' ')}
                  </span>
                </div>

                {/* Tech Stack Chips */}
                <div className="flex flex-wrap gap-1 mt-3">
                  {(p.tech_stack || []).slice(0, 4).map(tech => (
                    <span key={tech} className="text-[10px] px-2 py-0.5 bg-slate-900 text-slate-300 rounded border border-slate-800 font-mono">
                      {tech}
                    </span>
                  ))}
                  {(p.tech_stack || []).length > 4 && (
                    <span className="text-[10px] px-1.5 py-0.5 bg-slate-900 text-slate-400 rounded">
                      +{p.tech_stack.length - 4}
                    </span>
                  )}
                </div>

                {/* Active Blocker or Next Action */}
                {(p.active_blocker || p.recommended_next_action) && (
                  <div className="mt-3 p-2 rounded-lg bg-slate-900/60 border border-slate-800 text-xs">
                    {p.active_blocker && (
                      <div className="text-amber-300 font-medium truncate">
                        ⚠️ Blocker: <span className="font-normal text-slate-300">{p.active_blocker}</span>
                      </div>
                    )}
                    {p.recommended_next_action && (
                      <div className="text-indigo-300 font-medium truncate mt-0.5">
                        👉 Next: <span className="font-normal text-slate-300">{p.recommended_next_action}</span>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Card Footer Actions */}
              <div className="mt-4 pt-3 border-t border-slate-800 flex items-center justify-between">
                <button
                  onClick={() => onSelectProject(p)}
                  className="text-xs text-indigo-400 hover:text-indigo-300 font-medium flex items-center space-x-1"
                >
                  <span>Deep Dive</span>
                  <span>→</span>
                </button>
                <div className="flex items-center space-x-1">
                  {p.status !== 'ACTIVE' && (
                    <button
                      onClick={() => onUpdateStatus(p.id, 'ACTIVE')}
                      title="Set to Active"
                      className="p-1 rounded bg-slate-800 hover:bg-slate-700 text-emerald-400 text-xs"
                    >
                      ▶
                    </button>
                  )}
                  {p.status === 'ACTIVE' && (
                    <button
                      onClick={() => onUpdateStatus(p.id, 'PAUSED')}
                      title="Pause Project"
                      className="p-1 rounded bg-slate-800 hover:bg-slate-700 text-amber-400 text-xs"
                    >
                      ⏸
                    </button>
                  )}
                  {p.status !== 'ARCHIVED' && (
                    <button
                      onClick={() => onUpdateStatus(p.id, 'ARCHIVED')}
                      title="Archive Project"
                      className="p-1 rounded bg-slate-800 hover:bg-slate-700 text-rose-400 text-xs"
                    >
                      🗄
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
