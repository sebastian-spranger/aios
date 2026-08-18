import React, { useState, useEffect, useRef } from 'react';
import { authFetch } from '../api.js';

const QUICK_PROMPTS = [
  "🎯 What should I focus on today?",
  "🚀 Which project has the highest ROI leverage?",
  "🛑 What projects should be paused or archived?",
  "💡 Explain the C3 Architectural Laws for AIOS"
];

export default function AIAdvisorChat() {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: "👋 **Welcome to your Strategic CTO Advisor.**\n\nI have loaded your entire project ecosystem, 12-dimensional health metrics, and codified organizational laws.\n\nHow can I help multiply your founder leverage today?"
    }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async (userMsg) => {
    const textToSend = userMsg || input;
    if (!textToSend.trim() || loading) return;

    const newMessages = [...messages, { role: 'user', content: textToSend }];
    setMessages(newMessages);
    setInput('');
    setLoading(true);

    try {
      const res = await authFetch('/api/v1/advisor/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: textToSend })
      });


      if (res.ok) {
        const data = await res.json();
        setMessages([...newMessages, { role: 'assistant', content: data.reply }]);
      } else {
        setMessages([...newMessages, { role: 'assistant', content: "⚠️ Advisor temporary offline. Check backend connection." }]);
      }
    } catch (e) {
      setMessages([...newMessages, { role: 'assistant', content: `⚠️ Error: ${e.message}` }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-4">
      {/* Chat Container */}
      <div className="glass-panel rounded-2xl p-6 min-h-[550px] flex flex-col justify-between border border-slate-800 shadow-2xl">
        {/* Messages Scroll Area */}
        <div className="space-y-4 overflow-y-auto max-h-[440px] pr-2">
          {messages.map((m, i) => (
            <div
              key={i}
              className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-[80%] p-4 rounded-2xl text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-indigo-600 text-white rounded-br-none shadow-md shadow-indigo-600/30'
                    : 'bg-slate-900 text-slate-200 border border-slate-800 rounded-bl-none'
                }`}
              >
                <div className="whitespace-pre-wrap font-sans">{m.content}</div>
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex justify-start">
              <div className="bg-slate-900 text-slate-400 p-4 rounded-2xl border border-slate-800 text-xs flex items-center space-x-2">
                <span className="w-2 h-2 rounded-full bg-indigo-400 animate-ping"></span>
                <span>Reasoning with DeepSeek V4 Pro...</span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Quick Suggestion Chips */}
        <div className="pt-4 border-t border-slate-800 space-y-3">
          <div className="flex flex-wrap gap-2">
            {QUICK_PROMPTS.map((q, idx) => (
              <button
                key={idx}
                onClick={() => handleSend(q)}
                className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>

          {/* Input Box */}
          <div className="flex items-center space-x-2">
            <input
              type="text"
              placeholder="Ask for strategic advice, project tradeoffs, or roadmap decisions..."
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && handleSend()}
              className="flex-1 px-4 py-3 rounded-xl bg-slate-900 border border-slate-700 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
            />
            <button
              onClick={() => handleSend()}
              disabled={loading || !input.trim()}
              className="px-6 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-sm transition-all shadow-lg shadow-indigo-600/30 disabled:opacity-50"
            >
              Send
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
