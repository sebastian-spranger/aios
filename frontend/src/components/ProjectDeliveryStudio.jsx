import React, { useState, useEffect } from 'react';
import { 
  Rocket, CheckCircle2, Circle, Clock, AlertTriangle, Sparkles, 
  ChevronRight, ChevronDown, Bot, User, Code2, Play, RefreshCw, 
  ArrowRight, ShieldCheck, Zap, Layers, FileCode2, Copy, Check
} from 'lucide-react';

export default function ProjectDeliveryStudio({ activeProjectId, onSelectProject }) {
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(activeProjectId || '');
  const [boardData, setBoardData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [actionMessage, setActionMessage] = useState('');
  const [expandedMilestones, setExpandedMilestones] = useState({});
  const [activeTaskSolution, setActiveTaskSolution] = useState(null);
  const [copiedCode, setCopiedCode] = useState(false);

  // Helper for auth headers
  const getAuthHeaders = () => {
    const token = localStorage.getItem('aios_session_token');
    return {
      'Content-Type': 'application/json',
      ...(token ? { 'Authorization': `Bearer ${token}` } : {})
    };
  };

  // 1. Fetch all projects for selector
  useEffect(() => {
    const fetchProjects = async () => {
      try {
        const res = await fetch('/api/v1/projects/', { headers: getAuthHeaders() });
        if (res.ok) {
          const data = await res.json();
          setProjects(data);
          if (!selectedProjectId && data.length > 0) {
            setSelectedProjectId(data[0].id);
          }
        }
      } catch (err) {
        console.error("Failed to load projects:", err);
      }
    };
    fetchProjects();
  }, []);

  // Sync prop changes
  useEffect(() => {
    if (activeProjectId) {
      setSelectedProjectId(activeProjectId);
    }
  }, [activeProjectId]);

  // 2. Fetch sprint board for selected project
  const fetchBoard = async (projectId) => {
    if (!projectId) return;
    setLoading(true);
    try {
      const res = await fetch(`/api/v1/pm/projects/${projectId}/board`, { headers: getAuthHeaders() });
      if (res.ok) {
        const data = await res.json();
        setBoardData(data);
        // Expand first 2 milestones by default
        const expanded = {};
        data.milestones.forEach((m, idx) => {
          if (idx < 2) expanded[m.id] = true;
        });
        setExpandedMilestones(expanded);
      }
    } catch (err) {
      console.error("Failed to load sprint board:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedProjectId) {
      fetchBoard(selectedProjectId);
    }
  }, [selectedProjectId]);

  // 3. Generate Roadmap via DeepSeek V4 Pro (Architect)
  const handleGenerateRoadmap = async () => {
    if (!selectedProjectId || actionLoading) return;
    setActionLoading(true);
    setActionMessage('DeepSeek V4 Pro (Architect) analysiert Codebase & plant Meilenstein-Roadmap...');
    try {
      const res = await fetch(`/api/v1/pm/projects/${selectedProjectId}/roadmap/generate`, {
        method: 'POST',
        headers: getAuthHeaders()
      });
      if (res.ok) {
        await fetchBoard(selectedProjectId);
      }
    } catch (err) {
      console.error("Roadmap generation failed:", err);
    } finally {
      setActionLoading(false);
      setActionMessage('');
    }
  };

  // 4. Breakdown Milestone via DeepSeek Flash
  const handleBreakdownMilestone = async (milestoneId) => {
    if (actionLoading) return;
    setActionLoading(true);
    setActionMessage('DeepSeek Flash zerlegt Meilenstein in atomare Tickets...');
    try {
      const res = await fetch(`/api/v1/pm/milestones/${milestoneId}/breakdown`, {
        method: 'POST',
        headers: getAuthHeaders()
      });
      if (res.ok) {
        await fetchBoard(selectedProjectId);
        setExpandedMilestones(prev => ({ ...prev, [milestoneId]: true }));
      }
    } catch (err) {
      console.error("Breakdown failed:", err);
    } finally {
      setActionLoading(false);
      setActionMessage('');
    }
  };

  // 5. Solve Task via DeepSeek-V3
  const handleSolveTask = async (task) => {
    if (actionLoading) return;
    setActionLoading(true);
    setActionMessage(`DeepSeek generiert Lösung & Code für "${task.title}"...`);
    try {
      const res = await fetch(`/api/v1/pm/tasks/${task.id}/solve`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({ mode: 'auto_plan' })
      });
      if (res.ok) {
        const data = await res.json();
        setActiveTaskSolution({
          task,
          ...data
        });
      }
    } catch (err) {
      console.error("Task solve failed:", err);
    } finally {
      setActionLoading(false);
      setActionMessage('');
    }
  };

  // 6. Toggle Task Status
  const handleToggleTaskStatus = async (task) => {
    const newStatus = task.status === 'DONE' ? 'TODO' : 'DONE';
    try {
      const res = await fetch(`/api/v1/pm/tasks/${task.id}/status`, {
        method: 'PATCH',
        headers: getAuthHeaders(),
        body: JSON.stringify({ status: newStatus })
      });
      if (res.ok) {
        const updatedBoard = await res.json();
        setBoardData(updatedBoard);
      }
    } catch (err) {
      console.error("Failed to update status:", err);
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 2000);
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Top Header & Project Selector Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-slate-900/80 border border-slate-800 backdrop-blur-xl p-5 rounded-3xl shadow-xl">
        <div>
          <div className="flex items-center space-x-2">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-indigo-500 to-violet-600 flex items-center justify-center shadow-lg shadow-indigo-500/25">
              <Rocket className="w-4 h-4 text-white" />
            </div>
            <h1 className="text-xl font-bold text-white tracking-tight">Project Delivery & Sprints</h1>
            <span className="text-[10px] font-mono uppercase bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 px-2 py-0.5 rounded-full">
              DeepSeek Multi-Agent
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Autonome Meilenstein-Planung, Ticket-Dekomposition und KI-Aufgabenlösung bis zum 100% Launch.
          </p>
        </div>

        {/* Project Selector Dropdown */}
        <div className="flex items-center space-x-3">
          <label className="text-xs text-slate-400 font-medium">Projekt:</label>
          <select
            value={selectedProjectId}
            onChange={(e) => {
              setSelectedProjectId(e.target.value);
              if (onSelectProject) onSelectProject(e.target.value);
            }}
            className="bg-slate-950/80 border border-slate-700 text-slate-200 text-xs rounded-xl px-3.5 py-2 focus:outline-none focus:border-indigo-500 font-medium"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.status})
              </option>
            ))}
          </select>

          <button
            onClick={handleGenerateRoadmap}
            disabled={actionLoading || !selectedProjectId}
            className="flex items-center space-x-2 px-4 py-2 bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white rounded-xl text-xs font-semibold shadow-lg shadow-indigo-600/30 transition-all disabled:opacity-50"
          >
            <Sparkles className={`w-3.5 h-3.5 ${actionLoading ? 'animate-spin' : ''}`} />
            <span>Auto-Plan Roadmap 🚀</span>
          </button>
        </div>
      </div>

      {/* Action Progress Overlay Banner */}
      {actionLoading && (
        <div className="p-4 rounded-2xl bg-indigo-950/60 border border-indigo-500/40 text-indigo-200 text-xs flex items-center space-x-3 shadow-lg shadow-indigo-950/50 animate-pulse">
          <div className="w-5 h-5 rounded-full border-2 border-indigo-400 border-t-transparent animate-spin flex-shrink-0" />
          <div className="font-mono">{actionMessage}</div>
        </div>
      )}

      {/* Main Board Content */}
      {loading ? (
        <div className="flex flex-col items-center justify-center p-16 space-y-3">
          <div className="w-10 h-10 rounded-2xl border-2 border-indigo-500/20 border-t-indigo-500 animate-spin" />
          <p className="text-xs font-mono text-slate-500">Lade Sprint Delivery Board...</p>
        </div>
      ) : boardData ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          {/* LEFT 2 COLS: Milestones & Task Checklist */}
          <div className="lg:col-span-2 space-y-6">
            
            {/* Delivery Progress Banner */}
            <div className="bg-slate-900/60 border border-slate-800/80 rounded-3xl p-6 backdrop-blur-xl">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h2 className="text-sm font-bold text-white flex items-center gap-2">
                    <span>Gesamt-Fortschritt</span>
                    <span className="text-xs font-mono text-indigo-400 bg-indigo-500/10 border border-indigo-500/20 px-2 py-0.5 rounded-full">
                      {boardData.overall_progress}%
                    </span>
                  </h2>
                  <p className="text-xs text-slate-400 mt-0.5">{boardData.project_purpose}</p>
                </div>
                <div className="flex items-center space-x-3 text-xs font-mono">
                  <div className="text-emerald-400 bg-emerald-950/40 border border-emerald-800/40 px-2.5 py-1 rounded-xl">
                    ROI: {boardData.calculated_roi.toFixed(1)}x
                  </div>
                  <div className="text-slate-300 bg-slate-800/60 border border-slate-700/60 px-2.5 py-1 rounded-xl">
                    Health: {boardData.health_score}%
                  </div>
                </div>
              </div>

              {/* Progress Bar */}
              <div className="w-full h-3 bg-slate-950 rounded-full overflow-hidden p-0.5 border border-slate-800">
                <div 
                  className="h-full rounded-full bg-gradient-to-r from-indigo-500 via-violet-500 to-emerald-400 transition-all duration-500"
                  style={{ width: `${boardData.overall_progress}%` }}
                />
              </div>
            </div>

            {/* Milestones Accordion */}
            <div className="space-y-4">
              <div className="flex items-center justify-between px-1">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Meilenstein-Roadmap ({boardData.milestones.length})</span>
                </h3>
              </div>

              {boardData.milestones.length === 0 ? (
                <div className="bg-slate-900/40 border border-dashed border-slate-800 rounded-3xl p-8 text-center space-y-3">
                  <Bot className="w-8 h-8 text-indigo-400 mx-auto" />
                  <div className="text-sm font-semibold text-slate-300">Noch keine Meilensteine definiert</div>
                  <p className="text-xs text-slate-500 max-w-md mx-auto">
                    Klicke oben auf <strong>"Auto-Plan Roadmap 🚀"</strong>, um DeepSeek V4 Pro die optimale Liefer-Roadmap für dieses Projekt generieren zu lassen.
                  </p>
                </div>
              ) : (
                boardData.milestones.map((m, idx) => {
                  const isExpanded = expandedMilestones[m.id];
                  const isDone = m.status === 'DONE' || m.progress_percent === 100;
                  
                  return (
                    <div 
                      key={m.id}
                      className="bg-slate-900/70 border border-slate-800/80 rounded-2xl overflow-hidden backdrop-blur-xl transition-all"
                    >
                      {/* Milestone Header Bar */}
                      <div 
                        onClick={() => setExpandedMilestones(prev => ({ ...prev, [m.id]: !prev[m.id] }))}
                        className="p-4 flex items-center justify-between cursor-pointer hover:bg-slate-800/40 transition-colors select-none"
                      >
                        <div className="flex items-center space-x-3">
                          <button 
                            type="button"
                            className="text-slate-400 hover:text-white"
                          >
                            {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                          </button>
                          
                          <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                            isDone ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-indigo-500/20 text-indigo-300 border border-indigo-500/30'
                          }`}>
                            {idx + 1}
                          </div>

                          <div>
                            <div className="text-xs font-bold text-slate-100 flex items-center gap-2">
                              <span>{m.title}</span>
                              {m.is_blocker && (
                                <span className="text-[10px] bg-red-950/60 border border-red-800/60 text-red-300 px-2 py-0.5 rounded-full flex items-center gap-1">
                                  <AlertTriangle className="w-3 h-3" /> Blocker
                                </span>
                              )}
                            </div>
                            <p className="text-[11px] text-slate-400 mt-0.5">{m.description}</p>
                          </div>
                        </div>

                        <div className="flex items-center space-x-3">
                          <div className="flex items-center space-x-2">
                            <span className="text-xs font-mono font-semibold text-slate-300">
                              {m.progress_percent}%
                            </span>
                            <div className="w-16 h-2 bg-slate-950 rounded-full overflow-hidden border border-slate-800">
                              <div 
                                className={`h-full ${isDone ? 'bg-emerald-400' : 'bg-indigo-500'}`}
                                style={{ width: `${m.progress_percent}%` }}
                              />
                            </div>
                          </div>

                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleBreakdownMilestone(m.id);
                            }}
                            className="text-[11px] text-indigo-400 hover:text-indigo-300 px-2.5 py-1 bg-indigo-950/40 hover:bg-indigo-900/50 border border-indigo-800/40 rounded-lg flex items-center space-x-1"
                          >
                            <Sparkles className="w-3 h-3" />
                            <span>+ Zerlegen</span>
                          </button>
                        </div>
                      </div>

                      {/* Expanded Tasks List */}
                      {isExpanded && (
                        <div className="p-4 pt-0 border-t border-slate-800/60 bg-slate-950/40 space-y-2 mt-1">
                          {m.tasks && m.tasks.length > 0 ? (
                            m.tasks.map((task) => {
                              const isTaskDone = task.status === 'DONE';
                              return (
                                <div 
                                  key={task.id}
                                  className={`p-3 rounded-xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-3 ${
                                    isTaskDone 
                                      ? 'bg-slate-900/30 border-slate-800/40 opacity-70' 
                                      : 'bg-slate-900/80 border-slate-800 hover:border-slate-700'
                                  }`}
                                >
                                  <div className="flex items-start space-x-3">
                                    <button
                                      onClick={() => handleToggleTaskStatus(task)}
                                      className="mt-0.5 flex-shrink-0 text-slate-400 hover:text-indigo-400 transition-colors"
                                    >
                                      {isTaskDone ? (
                                        <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                                      ) : (
                                        <Circle className="w-4 h-4 text-slate-500" />
                                      )}
                                    </button>
                                    <div>
                                      <div className={`text-xs font-semibold ${isTaskDone ? 'line-through text-slate-400' : 'text-slate-200'}`}>
                                        {task.title}
                                      </div>
                                      {task.description && (
                                        <p className="text-[11px] text-slate-400 mt-0.5">{task.description}</p>
                                      )}
                                      {task.acceptance_criteria && (
                                        <div className="text-[10px] font-mono text-indigo-300/80 mt-1 flex items-center gap-1">
                                          <Check className="w-3 h-3 text-indigo-400" />
                                          <span>DoD: {task.acceptance_criteria}</span>
                                        </div>
                                      )}
                                    </div>
                                  </div>

                                  <div className="flex items-center space-x-2 self-end md:self-center">
                                    <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full border flex items-center gap-1 ${
                                      task.assigned_to === 'FOUNDER' 
                                        ? 'bg-amber-950/40 text-amber-300 border-amber-800/40' 
                                        : 'bg-indigo-950/40 text-indigo-300 border-indigo-800/40'
                                    }`}>
                                      {task.assigned_to === 'FOUNDER' ? <User className="w-2.5 h-2.5" /> : <Bot className="w-2.5 h-2.5" />}
                                      {task.assigned_to === 'FOUNDER' ? 'Founder Gate' : 'AI Agent'}
                                    </span>

                                    <button
                                      onClick={() => handleSolveTask(task)}
                                      disabled={actionLoading}
                                      className="text-[11px] font-medium text-white px-2.5 py-1 rounded-lg bg-indigo-600/80 hover:bg-indigo-600 border border-indigo-500/40 shadow-sm flex items-center space-x-1 transition-all"
                                    >
                                      <Zap className="w-3 h-3 text-amber-300" />
                                      <span>⚡ KI-Lösung</span>
                                    </button>
                                  </div>
                                </div>
                              );
                            })
                          ) : (
                            <div className="py-3 text-center text-xs text-slate-500 font-mono">
                              Keine Tasks vorhanden. Klicke auf "+ Zerlegen" oben.
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </div>

          {/* RIGHT 1 COL: AI Task Solver Drawer & Agent Execution Logs */}
          <div className="space-y-6">
            
            {/* Active AI Solver Output */}
            {activeTaskSolution ? (
              <div className="bg-slate-900/90 border border-indigo-500/50 rounded-3xl p-5 backdrop-blur-2xl shadow-2xl space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div className="flex items-center space-x-2">
                    <div className="w-7 h-7 rounded-xl bg-indigo-600/30 border border-indigo-500/40 flex items-center justify-center">
                      <Zap className="w-4 h-4 text-amber-300" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-white">KI-Lösungsplan</h4>
                      <p className="text-[10px] text-slate-400 truncate max-w-[200px]">
                        {activeTaskSolution.task.title}
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => copyToClipboard(activeTaskSolution.solution_plan)}
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs flex items-center gap-1"
                  >
                    {copiedCode ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                    <span>{copiedCode ? 'Kopiert!' : 'Kopieren'}</span>
                  </button>
                </div>

                <div className="max-h-96 overflow-y-auto pr-1 text-xs text-slate-300 leading-relaxed font-mono whitespace-pre-wrap bg-slate-950/80 p-3.5 rounded-2xl border border-slate-800">
                  {activeTaskSolution.solution_plan}
                </div>

                <div className="flex items-center justify-between pt-1">
                  <button
                    onClick={() => {
                      handleToggleTaskStatus(activeTaskSolution.task);
                      setActiveTaskSolution(null);
                    }}
                    className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs shadow-lg shadow-emerald-600/30 transition-all flex items-center justify-center space-x-2"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Task als ERLEDIGT markieren</span>
                  </button>
                </div>
              </div>
            ) : (
              <div className="bg-slate-900/60 border border-slate-800/80 rounded-3xl p-6 backdrop-blur-xl text-center space-y-3">
                <div className="w-10 h-10 rounded-2xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center mx-auto">
                  <Zap className="w-5 h-5 text-indigo-400" />
                </div>
                <h4 className="text-xs font-bold text-slate-200">DeepSeek Task Solver</h4>
                <p className="text-[11px] text-slate-400">
                  Klicke bei einem beliebigen Task auf <strong>"⚡ KI-Lösung"</strong>, um sofort konkreten Code, Shell-Befehle und Verifikationsschritte von DeepSeek zu erhalten.
                </p>
              </div>
            )}

            {/* Recent Agent Execution Logs */}
            <div className="bg-slate-900/60 border border-slate-800/80 rounded-3xl p-5 backdrop-blur-xl space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-indigo-400" />
                <span>Agent Execution Runs</span>
              </h4>

              <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {boardData.recent_agent_runs && boardData.recent_agent_runs.length > 0 ? (
                  boardData.recent_agent_runs.map((run) => (
                    <div 
                      key={run.id}
                      className="p-3 rounded-xl bg-slate-950/60 border border-slate-800/60 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-slate-200">{run.agent_role}</span>
                        <span className="text-[10px] font-mono text-indigo-400 bg-indigo-950/40 px-1.5 py-0.5 rounded">
                          {run.model_used}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-400 line-clamp-2">{run.prompt}</p>
                    </div>
                  ))
                ) : (
                  <div className="text-center py-4 text-xs text-slate-500 font-mono">
                    Noch keine Agent Runs aufgezeichnet.
                  </div>
                )}
              </div>
            </div>

          </div>

        </div>
      ) : null}
    </div>
  );
}
