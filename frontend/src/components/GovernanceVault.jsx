import React, { useState, useEffect } from 'react';
import { Layers, FileText, ShieldCheck, RefreshCw, BookOpen, Compass } from 'lucide-react';
import { authFetch } from '../api.js';

export default function GovernanceVault() {
  const [vault, setVault] = useState({});
  const [loading, setLoading] = useState(true);
  const [activeDoc, setActiveDoc] = useState('README');

  const fetchVault = async () => {
    try {
      setLoading(true);
      const res = await authFetch('/api/v1/governance/vault');
      if (res.ok) {
        const data = await res.json();
        setVault(data.vault || {});
      }
    } catch (err) {
      console.error("Failed loading vault:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchVault();
  }, []);

  const docTabs = [
    { key: 'README', label: 'README', icon: BookOpen, desc: 'Purpose, capabilities, and project overview' },
    { key: 'ARCHITECTURE', label: 'Architecture', icon: Compass, desc: 'Components, trust boundaries, and data flows' },
    { key: 'SETUP', label: 'Setup guide', icon: FileText, desc: 'Local development and verification steps' },
    { key: 'SECURITY', label: 'Security policy', icon: ShieldCheck, desc: 'Release boundaries and vulnerability reporting' },
  ];

  const currentFile = vault[activeDoc] || { content: 'Select a document...' };

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-slate-900/60 p-6 rounded-2xl border border-slate-800 backdrop-blur-sm">
        <div>
          <div className="flex items-center space-x-3">
            <h1 className="text-2xl font-extrabold text-white tracking-tight">AIOS Public Documentation</h1>
            <span className="px-2.5 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 font-mono text-xs border border-indigo-500/20 font-semibold flex items-center gap-1">
              <Layers className="w-3.5 h-3.5" />
              Repository Reference
            </span>
          </div>
          <p className="text-slate-400 text-sm mt-1">
            Public architecture, setup, and security documentation for this repository.
          </p>
        </div>
        <button
          onClick={fetchVault}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold border border-slate-700 transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Reload documents
        </button>
      </div>

      {/* Grid Layout: Doc Selector on Left, Rendered Content on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
        {/* Left 1 Col: Document Selector */}
        <div className="space-y-3">
          <span className="text-xs font-mono uppercase text-slate-400 px-1">Public documents</span>
          {docTabs.map((doc) => (
            <button
              key={doc.key}
              onClick={() => setActiveDoc(doc.key)}
              className={`w-full p-4 rounded-xl text-left border transition flex flex-col justify-between space-y-1 ${
                activeDoc === doc.key
                  ? 'bg-indigo-950/40 border-indigo-500/60 ring-1 ring-indigo-500/30 text-white shadow-lg'
                  : 'bg-slate-900/60 border-slate-800 text-slate-300 hover:bg-slate-850 hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-sm">{doc.label}</span>
              </div>
              <p className="text-xs text-slate-400 leading-snug">{doc.desc}</p>
            </button>
          ))}
        </div>

        {/* Right 3 Cols: Rendered Markdown Content */}
        <div className="lg:col-span-3 bg-slate-900/80 rounded-2xl border border-slate-800 p-8 shadow-xl space-y-6">
          <div className="flex items-center justify-between border-b border-slate-800 pb-4">
            <div>
              <h2 className="text-xl font-bold text-white">
                {docTabs.find((d) => d.key === activeDoc)?.label || activeDoc}
              </h2>
              {currentFile.path && (
                <span className="text-xs font-mono text-slate-500">
                  Pfad: {currentFile.path} ({((currentFile.size_bytes || 0) / 1024).toFixed(1)} KB)
                </span>
              )}
            </div>
          </div>

          {loading ? (
            <div className="py-20 text-center text-slate-400 flex items-center justify-center gap-2 font-mono text-sm">
              <RefreshCw className="w-4 h-4 animate-spin text-indigo-400" />
              Lade Dokument...
            </div>
          ) : (
            <div className="prose prose-invert max-w-none prose-pre:bg-slate-950 prose-pre:border prose-pre:border-slate-800 prose-headings:text-slate-100 prose-p:text-slate-300 prose-a:text-indigo-400">
              <pre className="text-xs text-slate-200 font-mono whitespace-pre-wrap leading-relaxed bg-slate-950 p-6 rounded-xl border border-slate-800 overflow-x-auto max-h-[700px]">
                {currentFile.content}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
