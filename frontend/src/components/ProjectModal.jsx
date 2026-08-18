import React from 'react';

export default function ProjectModal({ project, onClose, onUpdateStatus }) {
  if (!project) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
      <div className="glass-panel w-full max-w-2xl max-h-[85vh] overflow-y-auto rounded-2xl p-6 border border-slate-700 shadow-2xl relative">
        {/* Close button */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-slate-400 hover:text-white text-lg p-2 rounded-lg bg-slate-800"
        >
          ✕
        </button>

        {/* Header */}
        <div className="flex items-center space-x-3">
          <div className="w-12 h-12 rounded-xl bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center text-2xl">
            📁
          </div>
          <div>
            <h2 className="text-xl font-bold text-white">{project.name}</h2>
            <p className="text-xs font-mono text-slate-400">{project.path}</p>
          </div>
        </div>

        {/* 12-D Scores Grid */}
        <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 mt-6 p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-center">
          <div>
            <div className="text-[10px] text-slate-400 uppercase">ROI</div>
            <div className="text-sm font-bold text-indigo-400 font-mono">{project.calculated_roi?.toFixed(2)}x</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400 uppercase">Value</div>
            <div className="text-sm font-bold text-emerald-400 font-mono">{project.business_value_score}/10</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400 uppercase">Fit</div>
            <div className="text-sm font-bold text-cyan-400 font-mono">{project.strategic_fit_score}/10</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400 uppercase">Effort</div>
            <div className="text-sm font-bold text-amber-400 font-mono">{project.effort_estimate_score}/10</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400 uppercase">Momentum</div>
            <div className="text-sm font-bold text-purple-400 font-mono">{project.momentum_score}/10</div>
          </div>
          <div>
            <div className="text-[10px] text-slate-400 uppercase">Risk</div>
            <div className="text-sm font-bold text-rose-400 font-mono">{project.risk_score}/10</div>
          </div>
        </div>

        {/* Purpose & Description */}
        <div className="mt-5 space-y-4">
          <div>
            <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">Purpose & Scope</h4>
            <p className="text-sm text-slate-300 mt-1 p-3 rounded-lg bg-slate-900 border border-slate-800 leading-relaxed">
              {project.purpose || 'No extensive description found in local documentation.'}
            </p>
          </div>

          {/* Tech Stack */}
          <div>
            <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">Detected Tech Stack</h4>
            <div className="flex flex-wrap gap-2 mt-2">
              {(project.tech_stack || []).map(tech => (
                <span key={tech} className="px-2.5 py-1 rounded-md text-xs font-mono bg-slate-800 text-indigo-300 border border-indigo-500/20">
                  {tech}
                </span>
              ))}
            </div>
          </div>

          {/* Blocker & Next Action */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="p-3 rounded-lg bg-slate-900 border border-slate-800">
              <span className="text-xs font-semibold text-amber-400 uppercase">Active Blocker</span>
              <p className="text-xs text-slate-300 mt-1">{project.active_blocker || 'No active blocker identified.'}</p>
            </div>
            <div className="p-3 rounded-lg bg-slate-900 border border-slate-800">
              <span className="text-xs font-semibold text-indigo-400 uppercase">Recommended Next Step</span>
              <p className="text-xs text-slate-300 mt-1">{project.recommended_next_action || 'Continue current sprint execution.'}</p>
            </div>
          </div>

          {/* Quick Status Changers & Open In Delivery Button */}
          <div className="pt-4 border-t border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <span className="text-xs text-slate-400">Current Status: <strong className="text-white">{project.status}</strong></span>
            <div className="flex flex-wrap items-center gap-2">
              {onOpenDelivery && (
                <button
                  onClick={() => onOpenDelivery(project.id)}
                  className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white shadow-md shadow-indigo-600/30 flex items-center space-x-1"
                >
                  <span>🚀 Delivery Hub</span>
                </button>
              )}
              <button
                onClick={() => onUpdateStatus(project.id, 'ACTIVE')}
                className="px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white"
              >
                Mark Active
              </button>
              <button
                onClick={() => onUpdateStatus(project.id, 'PAUSED')}
                className="px-3 py-1.5 rounded-lg text-xs font-medium bg-amber-600 hover:bg-amber-500 text-white"
              >
                Pause
              </button>
              <button
                onClick={() => onUpdateStatus(project.id, 'ARCHIVED')}
                className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-rose-300 border border-rose-500/30"
              >
                Archive
              </button>
            </div>
          </div>

        </div>
      </div>
    </div>
  );
}
