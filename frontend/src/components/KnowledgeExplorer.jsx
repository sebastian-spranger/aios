import React, { useState, useEffect } from 'react';
import { authFetch } from '../api.js';

const CONFIDENCE_BADGES = {
  C3_LAW: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  C2_VALIDATED: 'bg-blue-500/20 text-blue-300 border-blue-500/40',
  C1_CANDIDATE: 'bg-slate-700/50 text-slate-300 border-slate-600'
};

export default function KnowledgeExplorer() {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [confidence, setConfidence] = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [selectedNode, setSelectedNode] = useState(null);

  const fetchKnowledge = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (query) params.append('q', query);
      if (category) params.append('category', category);
      if (confidence) params.append('min_confidence', confidence);
      params.append('limit', '50');

      const res = await authFetch(`/api/v1/knowledge/search?${params.toString()}`);
      if (res.ok) {
        const data = await res.json();
        setResults(data.results || []);
      }
    } catch (e) {
      console.error("Search failed:", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchKnowledge();
  }, [category, confidence]);

  const handlePromote = async (nodeId, targetConf) => {
    try {
      const res = await authFetch('/api/v1/knowledge/promote', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ node_id: nodeId, target_confidence: targetConf })
      });
      if (res.ok) {
        fetchKnowledge();
        if (selectedNode && selectedNode.id === nodeId) {
          setSelectedNode({ ...selectedNode, confidence_level: targetConf });
        }
      }
    } catch (e) {
      console.error("Promotion failed:", e);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1. Search & Filter Bar */}
      <div className="glass-panel p-4 rounded-xl space-y-4">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <input
              type="text"
              placeholder="Search 5,700+ knowledge nodes, architecture patterns, and Graphify clusters..."
              value={query}
              onChange={e => setQuery(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && fetchKnowledge()}
              className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500 font-sans"
            />
            <span className="absolute left-3.5 top-3 text-slate-500 text-sm">🔍</span>
          </div>
          <button
            onClick={fetchKnowledge}
            className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-sm transition-all shadow-md shadow-indigo-600/20"
          >
            Search
          </button>
        </div>

        {/* Filter Pills */}
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-800">
          <span className="text-xs text-slate-400 font-medium">Confidence:</span>
          {['', 'C3_LAW', 'C2_VALIDATED', 'C1_CANDIDATE'].map(c => (
            <button
              key={c}
              onClick={() => setConfidence(c)}
              className={`px-2.5 py-1 rounded-lg text-xs font-mono transition-all ${
                confidence === c
                  ? 'bg-indigo-600 text-white font-semibold'
                  : 'bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800'
              }`}
            >
              {c ? c.replace('_', ' ') : 'All Levels'}
            </button>
          ))}

          <span className="text-xs text-slate-400 font-medium ml-4">Category:</span>
          {['', 'LLM_RULE', 'ARCHITECTURE', 'SCRAPING', 'GRAPHIFY_COMMUNITY'].map(cat => (
            <button
              key={cat}
              onClick={() => setCategory(cat)}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium transition-all ${
                category === cat
                  ? 'bg-indigo-600 text-white'
                  : 'bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800'
              }`}
            >
              {cat ? cat.replace('_', ' ') : 'All Categories'}
            </button>
          ))}
        </div>
      </div>

      {/* 2. Results List & Detail Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Knowledge Cards */}
        <div className="lg:col-span-2 space-y-3 max-h-[70vh] overflow-y-auto pr-2">
          {loading && <div className="text-center py-8 text-slate-400">Searching knowledge base...</div>}
          {!loading && results.length === 0 && (
            <div className="glass-panel p-8 text-center rounded-xl text-slate-400">
              No knowledge nodes match your search.
            </div>
          )}
          {!loading && results.map(node => (
            <div
              key={node.id}
              onClick={() => setSelectedNode(node)}
              className={`glass-card p-4 rounded-xl cursor-pointer transition-all ${
                selectedNode?.id === node.id ? 'border-indigo-500/70 bg-slate-900/90' : ''
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center space-x-2">
                    <h4 className="font-semibold text-white text-sm hover:text-indigo-300">
                      {node.title}
                    </h4>
                  </div>
                  <p className="text-xs text-slate-400 mt-1 line-clamp-2 leading-relaxed">
                    {node.summary}
                  </p>
                </div>
                <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full border whitespace-nowrap ${CONFIDENCE_BADGES[node.confidence_level] || CONFIDENCE_BADGES.C1_CANDIDATE}`}>
                  {node.confidence_level}
                </span>
              </div>
              <div className="flex items-center space-x-3 mt-3 pt-2 border-t border-slate-800/80 text-[11px] text-slate-500">
                <span>📁 Category: <strong className="text-slate-400">{node.category}</strong></span>
                <span>🔄 Occurrences: <strong className="text-slate-400">{node.occurrences_count}</strong></span>
              </div>
            </div>
          ))}
        </div>

        {/* Right Column: Node Inspector & Promotion */}
        <div className="glass-panel p-5 rounded-xl h-fit sticky top-20">
          {selectedNode ? (
            <div className="space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full border ${CONFIDENCE_BADGES[selectedNode.confidence_level] || CONFIDENCE_BADGES.C1_CANDIDATE}`}>
                    {selectedNode.confidence_level}
                  </span>
                  <h3 className="text-base font-bold text-white mt-2">{selectedNode.title}</h3>
                </div>
              </div>

              <div>
                <span className="text-[11px] uppercase font-semibold text-slate-400">Summary</span>
                <p className="text-xs text-slate-200 mt-1 leading-relaxed p-3 rounded-lg bg-slate-900 border border-slate-800">
                  {selectedNode.summary}
                </p>
              </div>

              <div>
                <span className="text-[11px] uppercase font-semibold text-slate-400">Full Content / Definition</span>
                <pre className="text-xs text-slate-300 mt-1 p-3 rounded-lg bg-slate-900 border border-slate-800 overflow-x-auto whitespace-pre-wrap font-mono max-h-48">
                  {selectedNode.full_content}
                </pre>
              </div>

              {/* Promotion Actions */}
              <div className="pt-3 border-t border-slate-800">
                <span className="text-[11px] uppercase font-semibold text-slate-400">Promote Rule</span>
                <div className="flex items-center space-x-2 mt-2">
                  {selectedNode.confidence_level !== 'C2_VALIDATED' && selectedNode.confidence_level !== 'C3_LAW' && (
                    <button
                      onClick={() => handlePromote(selectedNode.id, 'C2_VALIDATED')}
                      className="px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-500 text-white"
                    >
                      Promote to C2
                    </button>
                  )}
                  {selectedNode.confidence_level !== 'C3_LAW' && (
                    <button
                      onClick={() => handlePromote(selectedNode.id, 'C3_LAW')}
                      className="px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white"
                    >
                      Promote to C3 (Law)
                    </button>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="text-center py-12 text-slate-500 text-sm">
              👈 Select any knowledge node on the left to inspect full schema, community clusters, and promotion history.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
