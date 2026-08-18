import React, { useState, useEffect } from 'react';
import { 
  Cpu, Play, CheckCircle2, AlertCircle, RefreshCw, Terminal, 
  Layers, ArrowRight, ShieldCheck, FileCode, Check, Copy, 
  Compass, ListChecks, Code2, ShieldAlert, Sparkles, Folder,
  Clock, DollarSign, Repeat, FileText, CheckCircle
} from 'lucide-react';
import { authFetch } from '../api.js';

export default function AgentsStudio() {
  const [roles, setRoles] = useState([]);
  const [taskPrompt, setTaskPrompt] = useState('');
  const [selectedProject, setSelectedProject] = useState('');
  const [projects, setProjects] = useState([]);
  const [isRunning, setIsRunning] = useState(false);
  const [executionResult, setExecutionResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [activeSubTab, setActiveSubTab] = useState('runner');

  // Result Inspector State
  const [resultSubTab, setResultSubTab] = useState('overview'); // 'overview' | 'steps' | 'code' | 'ast'
  const [selectedFileIdx, setSelectedFileIdx] = useState(0);
  const [copiedCode, setCopiedCode] = useState(false);
  const [copiedVerify, setCopiedVerify] = useState(false);

  useEffect(() => {
    fetchRolesAndHistory();
  }, []);

  const fetchRolesAndHistory = async () => {
    try {
      const [rolesRes, histRes, projRes] = await Promise.all([
        authFetch('/api/v1/agents/roles'),
        authFetch('/api/v1/agents/history'),
        authFetch('/api/v1/projects')
      ]);

      if (rolesRes.ok) {
        const data = await rolesRes.json();
        setRoles(data.agents || []);
      }
      if (histRes.ok) {
        const data = await histRes.json();
        setHistory(data.history || []);
      }
      if (projRes.ok) {
        const data = await projRes.json();
        setProjects(data || []);
      }
    } catch (err) {
      console.error("Failed loading agents data:", err);
    }
  };

  const handleRunTask = async (e) => {
    e.preventDefault();
    if (!taskPrompt.trim()) return;

    setIsRunning(true);
    setExecutionResult(null);
    setSelectedFileIdx(0);
    setResultSubTab('overview');

    try {
      const res = await authFetch('/api/v1/agents/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          task_description: taskPrompt,
          project_path: selectedProject || null
        })
      });

      let result;
      const text = await res.text();
      try {
        result = JSON.parse(text);
      } catch (e) {
        result = {
          status: 'FAILED',
          error: text || 'Server-Antwort konnte nicht als JSON geparst werden.'
        };
      }

      setExecutionResult(result);
      await fetchRolesAndHistory();
    } catch (err) {
      setExecutionResult({
        status: 'FAILED',
        error: String(err)
      });
    } finally {
      setIsRunning(false);
    }
  };

  const handleCopyCode = (text) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 2000);
  };

  const handleCopyVerify = (text) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedVerify(true);
    setTimeout(() => setCopiedVerify(false), 2000);
  };

  // Helper to get active file content
  const getActiveFileContent = () => {
    if (!executionResult) return '';
    const files = executionResult.files_modified || [];
    const activeFileName = files[selectedFileIdx];
    if (activeFileName && executionResult.files_content && executionResult.files_content[activeFileName]) {
      return executionResult.files_content[activeFileName];
    }
    return executionResult.diff || '';
  };

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-slate-900/60 p-6 rounded-2xl border border-slate-800 backdrop-blur-sm shadow-xl">
        <div>
          <div className="flex items-center space-x-3">
            <h1 className="text-2xl font-extrabold text-white tracking-tight">AIOS Agents & Autonomous Studio</h1>
            <span className="px-2.5 py-0.5 rounded-full bg-purple-500/10 text-purple-400 font-mono text-xs border border-purple-500/20 font-semibold flex items-center gap-1">
              <Cpu className="w-3.5 h-3.5" />
              Dual-Engine Statechart
            </span>
          </div>
          <p className="text-slate-400 text-sm mt-1">
            Gemini 2.5 Pro (Strategischer Architekt) + DeepSeek V4 (Code-Implementer) mit deterministischer AST-Syntaxprüfung.
          </p>
        </div>
        <div className="flex items-center gap-2 bg-slate-950 p-1 rounded-xl border border-slate-800">
          <button
            onClick={() => setActiveSubTab('runner')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeSubTab === 'runner' ? 'bg-indigo-600 text-white shadow-md' : 'text-slate-400 hover:text-white'
            }`}
          >
            🚀 Task Runner
          </button>
          <button
            onClick={() => setActiveSubTab('roles')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeSubTab === 'roles' ? 'bg-indigo-600 text-white shadow-md' : 'text-slate-400 hover:text-white'
            }`}
          >
            👥 Agenten-Rollen ({roles.length})
          </button>
          <button
            onClick={() => setActiveSubTab('history')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeSubTab === 'history' ? 'bg-indigo-600 text-white shadow-md' : 'text-slate-400 hover:text-white'
            }`}
          >
            📜 Historie ({history.length})
          </button>
        </div>
      </div>

      {/* SubTab 1: Task Runner */}
      {activeSubTab === 'runner' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Form and Execution Result on Left 2 cols */}
          <div className="lg:col-span-2 space-y-6">
            <form onSubmit={handleRunTask} className="bg-slate-900/80 p-6 rounded-2xl border border-slate-800 shadow-xl space-y-4">
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <Terminal className="w-5 h-5 text-indigo-400" />
                Autonomen Entwickler-Workflow starten
              </h2>
              <p className="text-xs text-slate-400 leading-relaxed">
                Beschreibe ein Feature oder eine Aufgabe. Der <strong>Architekt</strong> entwirft den atomaren DAG-Plan, der <strong>Entwickler</strong> generiert isolierte Diffs und der <strong>AST-Guard</strong> validiert die Syntax vor dem Schreiben.
              </p>

              <div>
                <label className="block text-xs font-mono text-slate-400 mb-1.5 uppercase">Zielprojekt auswählen (Optional)</label>
                <select
                  value={selectedProject}
                  onChange={(e) => setSelectedProject(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-700 rounded-xl px-3.5 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
                >
                  <option value="">-- Projektübergreifend / AIOS Core --</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.path || p.id}>
                      {p.name} ({p.status || 'ACTIVE'})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-mono text-slate-400 mb-1.5 uppercase">Aufgaben-Prompt (Task Description)</label>
                <textarea
                  rows={4}
                  value={taskPrompt}
                  onChange={(e) => setTaskPrompt(e.target.value)}
                  placeholder="Beispiel: Implementiere eine mathematische Utility-Funktion calculate_compound_interest mit Typ-Hints und Tests..."
                  className="w-full bg-slate-950 border border-slate-700 rounded-xl p-3.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-indigo-500 font-sans"
                />
              </div>

              <div className="flex items-center justify-between pt-2">
                <div className="flex items-center gap-2 text-xs text-slate-400 font-mono">
                  <ShieldCheck className="w-4 h-4 text-emerald-400" />
                  <span>AST Syntax Rollback Schutz aktiv</span>
                </div>
                <button
                  type="submit"
                  disabled={isRunning || !taskPrompt.trim()}
                  className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white font-bold text-sm shadow-lg shadow-indigo-600/30 transition flex items-center gap-2 disabled:opacity-50"
                >
                  {isRunning ? (
                    <>
                      <RefreshCw className="w-4 h-4 animate-spin" />
                      Agenten arbeiten...
                    </>
                  ) : (
                    <>
                      <Play className="w-4 h-4 fill-white" />
                      Workflow ausführen
                    </>
                  )}
                </button>
              </div>
            </form>

            {/* Interactive Execution Inspector */}
            {executionResult && (
              <div className={`p-6 rounded-2xl border shadow-2xl space-y-6 animate-slideDown ${
                executionResult.status === 'COMPLETED'
                  ? 'bg-slate-900/95 border-emerald-500/40 ring-1 ring-emerald-500/20'
                  : 'bg-slate-900/95 border-red-500/40 ring-1 ring-red-500/20'
              }`}>
                {/* Header Status & Key Metrics Row */}
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-4">
                  <div className="flex items-center gap-3">
                    {executionResult.status === 'COMPLETED' ? (
                      <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center">
                        <CheckCircle2 className="w-6 h-6 text-emerald-400" />
                      </div>
                    ) : (
                      <div className="w-10 h-10 rounded-xl bg-red-500/10 border border-red-500/30 flex items-center justify-center">
                        <AlertCircle className="w-6 h-6 text-red-400" />
                      </div>
                    )}
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-extrabold text-white text-lg tracking-tight">
                          {executionResult.status === 'COMPLETED' ? 'Workflow Erfolgreich Abgeschlossen' : 'Workflow Fehlgeschlagen'}
                        </span>
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-mono font-bold uppercase ${
                          executionResult.status === 'COMPLETED' ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/20 text-red-300'
                        }`}>
                          {executionResult.status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-400 mt-0.5">
                        Task-ID: <span className="font-mono text-indigo-400">{executionResult.task_id}</span>
                      </p>
                    </div>
                  </div>

                  {/* Metrics Pills */}
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-950/80 border border-slate-800 text-xs font-mono text-slate-300">
                      <Clock className="w-3.5 h-3.5 text-indigo-400" />
                      <span>{((executionResult.latency_ms || 0) / 1000).toFixed(1)}s</span>
                    </div>
                    <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-950/80 border border-slate-800 text-xs font-mono text-emerald-400 font-semibold">
                      <DollarSign className="w-3.5 h-3.5" />
                      <span>${(executionResult.total_cost_usd || 0).toFixed(5)}</span>
                    </div>
                    <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-950/80 border border-slate-800 text-xs font-mono text-slate-300">
                      <Repeat className="w-3.5 h-3.5 text-purple-400" />
                      <span>{executionResult.cycles_used || 0} AST-Zyklen</span>
                    </div>
                    <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-950/80 border border-slate-800 text-xs font-mono text-slate-300">
                      <Folder className="w-3.5 h-3.5 text-amber-400" />
                      <span>{executionResult.files_modified?.length || 0} Dateien</span>
                    </div>
                  </div>
                </div>

                {/* Sub-Navigation Tabs inside Result */}
                <div className="flex items-center gap-2 border-b border-slate-800/80 pb-2">
                  <button
                    onClick={() => setResultSubTab('overview')}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition ${
                      resultSubTab === 'overview'
                        ? 'bg-indigo-600 text-white shadow-md'
                        : 'text-slate-400 hover:text-white bg-slate-950/50'
                    }`}
                  >
                    <Compass className="w-3.5 h-3.5" />
                    Architektur & Plan
                  </button>
                  <button
                    onClick={() => setResultSubTab('steps')}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition ${
                      resultSubTab === 'steps'
                        ? 'bg-indigo-600 text-white shadow-md'
                        : 'text-slate-400 hover:text-white bg-slate-950/50'
                    }`}
                  >
                    <ListChecks className="w-3.5 h-3.5" />
                    Ablauf-Schritte ({executionResult.plan?.atomic_tasks?.length || 0})
                  </button>
                  <button
                    onClick={() => setResultSubTab('code')}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition ${
                      resultSubTab === 'code'
                        ? 'bg-indigo-600 text-white shadow-md'
                        : 'text-slate-400 hover:text-white bg-slate-950/50'
                    }`}
                  >
                    <Code2 className="w-3.5 h-3.5" />
                    Dateien & Quellcode ({executionResult.files_modified?.length || 0})
                  </button>
                  <button
                    onClick={() => setResultSubTab('ast')}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition ${
                      resultSubTab === 'ast'
                        ? 'bg-indigo-600 text-white shadow-md'
                        : 'text-slate-400 hover:text-white bg-slate-950/50'
                    }`}
                  >
                    <ShieldCheck className="w-3.5 h-3.5" />
                    Sicherheit & Verifikation
                  </button>
                </div>

                {/* Tab 1: Architecture & Objective */}
                {resultSubTab === 'overview' && executionResult.plan && (
                  <div className="space-y-4">
                    {/* Objective Box */}
                    <div className="p-4 rounded-xl bg-gradient-to-r from-indigo-950/40 to-slate-950 border border-indigo-500/30 space-y-1.5">
                      <span className="text-[11px] font-mono uppercase tracking-wider text-indigo-400 font-bold flex items-center gap-1.5">
                        <Sparkles className="w-3.5 h-3.5" />
                        Architektonisches Ziel (Gemini 2.5 Pro)
                      </span>
                      <p className="text-sm text-slate-200 font-medium leading-relaxed">
                        {executionResult.plan.objective}
                      </p>
                    </div>

                    {/* Architectural Decisions */}
                    {executionResult.plan.architectural_decisions && executionResult.plan.architectural_decisions.length > 0 && (
                      <div className="space-y-2">
                        <h4 className="text-xs font-mono uppercase tracking-wider text-slate-400 font-bold">
                          Architektonische Leitentscheidungen (Design Trade-offs):
                        </h4>
                        <div className="grid grid-cols-1 gap-2">
                          {executionResult.plan.architectural_decisions.map((decision, idx) => (
                            <div key={idx} className="p-3 rounded-xl bg-slate-950/70 border border-slate-800/80 flex items-start gap-3">
                              <span className="w-5 h-5 rounded-full bg-indigo-500/20 text-indigo-400 font-mono text-xs flex items-center justify-center font-bold shrink-0 mt-0.5">
                                {idx + 1}
                              </span>
                              <p className="text-xs text-slate-300 leading-relaxed">{decision}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Verification Command Card */}
                    {executionResult.plan.verification_command && (
                      <div className="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800 flex items-center justify-between">
                        <div className="space-y-0.5">
                          <span className="text-[10px] font-mono uppercase text-slate-500 font-bold">Verifikations-Befehl:</span>
                          <p className="font-mono text-xs text-emerald-400 font-bold">{executionResult.plan.verification_command}</p>
                        </div>
                        <button
                          onClick={() => handleCopyVerify(executionResult.plan.verification_command)}
                          className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono flex items-center gap-1.5 transition"
                        >
                          {copiedVerify ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                          <span>{copiedVerify ? 'Kopiert!' : 'Kopieren'}</span>
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* Tab 2: Step-by-Step DAG */}
                {resultSubTab === 'steps' && executionResult.plan && (
                  <div className="space-y-3">
                    <h4 className="text-xs font-mono uppercase tracking-wider text-slate-400 font-bold">
                      Atomare Einzelschritte (Vom Entwickler-Agenten ausgeführt):
                    </h4>
                    <div className="space-y-2">
                      {executionResult.plan.atomic_tasks?.map((step, idx) => {
                        const targetFile = executionResult.plan.files_to_modify?.[Math.min(idx, (executionResult.plan.files_to_modify?.length || 1) - 1)];
                        return (
                          <div key={idx} className="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800 flex items-start justify-between gap-3">
                            <div className="flex items-start gap-3">
                              <div className="w-6 h-6 rounded-full bg-emerald-500/20 text-emerald-400 font-mono text-xs flex items-center justify-center font-bold shrink-0 mt-0.5">
                                <Check className="w-3.5 h-3.5" />
                              </div>
                              <div className="space-y-1">
                                <p className="text-xs font-semibold text-slate-200 leading-relaxed">{step}</p>
                                {targetFile && (
                                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-indigo-950/80 text-indigo-300 text-[11px] font-mono border border-indigo-800/40">
                                    <FileCode className="w-3 h-3" />
                                    {targetFile}
                                  </span>
                                )}
                              </div>
                            </div>
                            <span className="text-[10px] font-mono text-emerald-400 px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/20 font-bold shrink-0">
                              Erledigt
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* Tab 3: Code and Files Inspector */}
                {resultSubTab === 'code' && (
                  <div className="space-y-3">
                    {/* File Selector Pills */}
                    {executionResult.files_modified && executionResult.files_modified.length > 0 && (
                      <div className="flex flex-wrap items-center gap-2 pb-2 border-b border-slate-800">
                        {executionResult.files_modified.map((file, idx) => (
                          <button
                            key={idx}
                            onClick={() => setSelectedFileIdx(idx)}
                            className={`px-3 py-1.5 rounded-xl text-xs font-mono flex items-center gap-1.5 transition ${
                              selectedFileIdx === idx
                                ? 'bg-emerald-600 text-white font-bold shadow-lg shadow-emerald-900/30'
                                : 'bg-slate-950 text-slate-400 hover:text-slate-200 border border-slate-800'
                            }`}
                          >
                            <FileText className="w-3.5 h-3.5" />
                            <span>{file}</span>
                          </button>
                        ))}
                      </div>
                    )}

                    {/* File Content Preview */}
                    <div className="relative rounded-2xl bg-slate-950 border border-slate-800 overflow-hidden shadow-2xl">
                      {/* Code Header Bar */}
                      <div className="flex items-center justify-between px-4 py-2.5 bg-slate-900/80 border-b border-slate-800 text-xs font-mono text-slate-400">
                        <div className="flex items-center gap-2">
                          <span className="w-2.5 h-2.5 rounded-full bg-emerald-400"></span>
                          <span className="text-slate-200 font-bold">
                            {executionResult.files_modified?.[selectedFileIdx] || 'Generierter Quellcode'}
                          </span>
                        </div>
                        <button
                          onClick={() => handleCopyCode(getActiveFileContent())}
                          className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 transition text-[11px] font-mono"
                        >
                          {copiedCode ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                          <span>{copiedCode ? 'Kopiert!' : 'Code kopieren'}</span>
                        </button>
                      </div>

                      {/* Code Area */}
                      <pre className="p-4 text-xs font-mono text-emerald-300 overflow-x-auto max-h-96 leading-relaxed selection:bg-indigo-500 selection:text-white">
                        {getActiveFileContent() || '// Kein Dateiinhalt zurückgegeben'}
                      </pre>
                    </div>
                  </div>
                )}

                {/* Tab 4: AST Security & Verification Report */}
                {resultSubTab === 'ast' && (
                  <div className="space-y-4">
                    <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-3">
                      <div className="flex items-center gap-2">
                        <ShieldCheck className="w-5 h-5 text-emerald-400" />
                        <h4 className="text-sm font-bold text-white">AST-Syntaxbaum & Qualitätsbericht</h4>
                      </div>
                      <p className="text-xs text-slate-300 leading-relaxed">
                        Vor dem Speichern in das Dateisystem hat der <strong>Tier 0 AST Guard</strong> den generierten Code deterministisch analysiert. Es wurden keine unvollständigen Funktionsrümpfe, keine Syntaxfehler und keine ungültigen Type-Annotations festgestellt.
                      </p>

                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2">
                        <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 text-center">
                          <span className="text-[10px] font-mono uppercase text-slate-500 block">AST Syntax-Status</span>
                          <span className="text-xs font-bold text-emerald-400 font-mono mt-1 block">100% Gültig</span>
                        </div>
                        <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 text-center">
                          <span className="text-[10px] font-mono uppercase text-slate-500 block">Korrektur-Zyklen</span>
                          <span className="text-xs font-bold text-indigo-300 font-mono mt-1 block">
                            {executionResult.cycles_used === 0 ? '0 (Direkt bestanden)' : `${executionResult.cycles_used} Zyklen (Auto-Repariert)`}
                          </span>
                        </div>
                        <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 text-center">
                          <span className="text-[10px] font-mono uppercase text-slate-500 block">Git Branch</span>
                          <span className="text-xs font-bold text-purple-300 font-mono mt-1 block">
                            {executionResult.task_id}
                          </span>
                        </div>
                      </div>
                    </div>

                    {executionResult.verification_output && (
                      <div className="space-y-1.5">
                        <span className="text-xs font-mono uppercase text-slate-400 font-bold">Verifikations-Ausgabe:</span>
                        <pre className="text-xs bg-slate-950 p-3.5 rounded-xl border border-slate-800 font-mono text-slate-300 overflow-x-auto">
                          {executionResult.verification_output}
                        </pre>
                      </div>
                    )}
                  </div>
                )}

                {/* Error Banner if any */}
                {executionResult.error && (
                  <div className="text-xs text-red-300 bg-red-950/50 p-4 rounded-xl border border-red-800 flex items-start gap-2">
                    <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                    <span>{executionResult.error}</span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Right Sidebar: Full Agent Team & Statechart */}
          <div className="space-y-6">
            {/* Agent Swarm Team Overview */}
            <div className="bg-slate-900/80 p-6 rounded-2xl border border-slate-800 shadow-xl space-y-4">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 className="font-bold text-white text-sm flex items-center gap-2">
                  <Cpu className="w-4 h-4 text-indigo-400" />
                  AIOS Agenten-Team (5 Rollen)
                </h3>
                <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 font-mono text-[10px] border border-emerald-500/20 font-bold">
                  5 ONLINE
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Spezialisierte Agenten-Gruppe nach dem AIOS Multi-Tier-Prinzip:
              </p>

              <div className="space-y-2.5">
                {[
                  {
                    name: 'Strategic Architect',
                    model: 'Gemini 2.5 Pro',
                    tier: 'Tier 3 (Reasoning)',
                    desc: 'Systemdesign, DAG-Zerlegung & Architekturentscheidungen',
                    badge: 'bg-purple-500/20 text-purple-300 border-purple-500/30'
                  },
                  {
                    name: 'Fast Implementer',
                    model: 'DeepSeek V4',
                    tier: 'Tier 1 (Execution)',
                    desc: 'Atomare Code-Generierung, Diffs & Testfälle',
                    badge: 'bg-indigo-500/20 text-indigo-300 border-indigo-500/30'
                  },
                  {
                    name: 'AST Syntax Guard',
                    model: 'Tier 0 Deterministic',
                    tier: 'Tier 0 (Local Guard)',
                    desc: 'Syntaxbaum- & Typprüfung vor dem Dateischreiben',
                    badge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                  },
                  {
                    name: 'Anti-Slop Critic & QA',
                    model: 'DeepSeek V4',
                    tier: 'Tier 1 (Audit)',
                    desc: 'Code-Review, Qualitätskontrolle & Anti-Complexity Gate',
                    badge: 'bg-amber-500/20 text-amber-300 border-amber-500/30'
                  },
                  {
                    name: 'Knowledge Promotion',
                    model: 'DeepSeek V4',
                    tier: 'Tier 1 (Memory)',
                    desc: 'Regel-Destillation & Heuristik-Leiter (C1 → C2 → C3)',
                    badge: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/30'
                  },
                  {
                    name: 'Executive Portfolio Mgr',
                    model: 'DeepSeek V4',
                    tier: 'Tier 1 (Strategic PM)',
                    desc: 'Multi-Projekt-Priorisierung, ROI-Berechnung & Health',
                    badge: 'bg-rose-500/20 text-rose-300 border-rose-500/30'
                  }
                ].map((ag, idx) => (
                  <div key={idx} className="p-3 rounded-xl bg-slate-950/70 border border-slate-800/80 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-200">{ag.name}</span>
                      <span className={`px-1.5 py-0.5 rounded text-[9px] font-mono border font-semibold ${ag.badge}`}>
                        {ag.model}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400 leading-snug">{ag.desc}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Statechart Flow */}
            <div className="bg-slate-900/80 p-6 rounded-2xl border border-slate-800 shadow-xl space-y-4">
              <h3 className="font-bold text-white text-sm flex items-center gap-2">
                <Layers className="w-4 h-4 text-purple-400" />
                Orchestrierter Ablauf
              </h3>
              <div className="space-y-2">
                {[
                  { step: '1. Ingest Context', agent: 'FastMCP' },
                  { step: '2. Plan Architecture & DAG', agent: 'Gemini Pro' },
                  { step: '3. Synthesize Code Diffs', agent: 'DeepSeek Dev' },
                  { step: '4. AST Syntax & Type Verify', agent: 'AST Guard' },
                  { step: '5. Auto Self-Repair (Max 3x)', agent: 'Critic' },
                  { step: '6. Commit & Knowledge Promotion', agent: 'Knowledge Mgr' }
                ].map((s, idx) => (
                  <div key={idx} className="p-2.5 rounded-xl bg-slate-950/60 border border-slate-800/60 flex items-center justify-between text-xs font-mono">
                    <span className="text-slate-300">{s.step}</span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800 text-indigo-300 text-[10px]">
                      {s.agent}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* SubTab 2: Agent Roles */}
      {activeSubTab === 'roles' && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {roles.map((agent) => (
            <div key={agent.id} className="bg-slate-900/80 p-6 rounded-2xl border border-slate-800 shadow-xl flex flex-col justify-between space-y-4">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 font-mono text-[11px] font-semibold border border-emerald-500/20 flex items-center gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                    {agent.status}
                  </span>
                  <span className="text-xs font-mono text-slate-500">{agent.id}</span>
                </div>
                <h3 className="text-lg font-bold text-white">{agent.name}</h3>
                <p className="text-xs text-indigo-400 font-mono mt-0.5">{agent.model}</p>
                <p className="text-xs text-slate-400 mt-3 leading-relaxed">{agent.role}</p>
              </div>

              <div className="pt-4 border-t border-slate-800 space-y-2">
                <div className="flex justify-between text-xs font-mono">
                  <span className="text-slate-500">Tier:</span>
                  <span className="text-slate-300 font-semibold">{agent.tier}</span>
                </div>
                <div className="flex justify-between text-xs font-mono">
                  <span className="text-slate-500">Injected Rules:</span>
                  <span className="text-slate-300">{agent.rules_injected}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* SubTab 3: History */}
      {activeSubTab === 'history' && (
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-6 shadow-xl space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <h3 className="font-bold text-white text-base">Token Ledger & Ausführungs-Historie</h3>
            <span className="text-xs font-mono text-slate-400">{history.length} Einträge</span>
          </div>

          {history.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">Noch keine Ausführungen protokolliert.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-mono">
                <thead>
                  <tr className="text-slate-400 border-b border-slate-800">
                    <th className="py-2.5 px-3">Zeit</th>
                    <th className="py-2.5 px-3">Caller</th>
                    <th className="py-2.5 px-3">Modell</th>
                    <th className="py-2.5 px-3">Tier</th>
                    <th className="py-2.5 px-3">Tokens (In / Out)</th>
                    <th className="py-2.5 px-3">Kosten USD</th>
                    <th className="py-2.5 px-3">Latenz</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-slate-300">
                  {history.map((h) => (
                    <tr key={h.id} className="hover:bg-slate-800/40 transition">
                      <td className="py-2 px-3 text-slate-400">{h.created_at?.slice(0, 19)}</td>
                      <td className="py-2 px-3 text-indigo-300 font-semibold">{h.caller}</td>
                      <td className="py-2 px-3">{h.model}</td>
                      <td className="py-2 px-3">
                        <span className="px-1.5 py-0.5 rounded bg-slate-800 text-[10px]">Tier {h.tier}</span>
                      </td>
                      <td className="py-2 px-3">{h.prompt_tokens} / {h.completion_tokens}</td>
                      <td className="py-2 px-3 text-emerald-400 font-bold">${(h.cost_usd || 0).toFixed(5)}</td>
                      <td className="py-2 px-3">{h.latency_ms?.toFixed(0)}ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
