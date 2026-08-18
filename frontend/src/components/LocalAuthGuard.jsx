import React, { useEffect, useState } from 'react';
import { ArrowRight, AlertCircle, Key, Lock, Sparkles } from 'lucide-react';
import { authFetch, getAuthToken, setAuthSession } from '../api.js';

export default function LocalAuthGuard({ children }) {
  const [checking, setChecking] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);
  const [authEnabled, setAuthEnabled] = useState(false);
  const [inviteCode, setInviteCode] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const verifySession = async () => {
      try {
        const configRes = await fetch('/api/v1/auth/config');
        const config = configRes.ok ? await configRes.json() : { auth_enabled: false };
        setAuthEnabled(Boolean(config.auth_enabled));

        if (!config.auth_enabled) {
          setAuthenticated(true);
          return;
        }

        if (getAuthToken()) {
          const sessionRes = await authFetch('/api/v1/auth/session');
          setAuthenticated(sessionRes.ok);
        }
      } catch {
        setError('The AIOS backend could not be reached.');
      } finally {
        setChecking(false);
      }
    };

    verifySession();
  }, []);

  const verifyCode = async (event) => {
    event.preventDefault();
    if (!inviteCode.trim() || submitting) return;

    setSubmitting(true);
    setError('');
    try {
      const response = await fetch('/api/v1/auth/verify-code', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: inviteCode.trim() }),
      });
      const data = await response.json();
      if (!response.ok || !data.token) {
        setError(data.detail || 'The configured access code was rejected.');
        return;
      }
      setAuthSession(data.token, { email: data.email, role: data.role });
      setAuthenticated(true);
    } catch {
      setError('The AIOS backend could not be reached.');
    } finally {
      setSubmitting(false);
    }
  };

  if (checking) {
    return (
      <div className="min-h-screen bg-[#090d16] flex items-center justify-center text-slate-400">
        Checking local access...
      </div>
    );
  }

  if (authenticated || !authEnabled) return children;

  return (
    <div className="min-h-screen bg-[#080c14] text-slate-100 flex items-center justify-center p-4">
      <form
        onSubmit={verifyCode}
        className="max-w-md w-full bg-slate-900 border border-slate-800 rounded-2xl p-8 shadow-2xl"
      >
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold">AIOS access</h1>
            <p className="text-xs text-slate-400">Local backend authentication</p>
          </div>
        </div>
        <label className="block text-xs font-medium text-slate-300 mb-2" htmlFor="aios-access-code">
          Access code
        </label>
        <div className="relative">
          <input
            id="aios-access-code"
            type="password"
            value={inviteCode}
            onChange={(event) => setInviteCode(event.target.value)}
            className="w-full bg-slate-950 border border-slate-700 rounded-xl px-4 py-3 pl-10 text-sm"
            autoFocus
          />
          <Lock className="w-4 h-4 text-slate-500 absolute left-3.5 top-3.5" />
        </div>
        {error && (
          <div className="mt-4 p-3 rounded-xl bg-red-950/40 border border-red-800/60 text-red-300 text-xs flex gap-2">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span>{error}</span>
          </div>
        )}
        <button
          type="submit"
          disabled={submitting || !inviteCode.trim()}
          className="mt-5 w-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-medium py-3 px-4 rounded-xl text-sm flex items-center justify-center gap-2"
        >
          <Key className="w-4 h-4" />
          <span>{submitting ? 'Checking...' : 'Unlock dashboard'}</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
}
