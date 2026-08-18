import React, { useState, useEffect } from 'react';
import { useUser, useAuth, useClerk, SignIn } from '@clerk/clerk-react';
import { ShieldCheck, Lock, Sparkles, Key, AlertCircle, ArrowRight, LogIn, LogOut, CheckCircle2 } from 'lucide-react';
import { getAuthToken, setAuthSession, clearAuthSession, authFetch } from '../api.js';

export default function AuthGuard({ children }) {
  const { isSignedIn, user: clerkUser, isLoaded: clerkLoaded } = useUser();
  const { getToken } = useAuth();
  const { signOut } = useClerk();

  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [authConfig, setAuthConfig] = useState({
    auth_enabled: false,
    clerk_enabled: false,
    clerk_publishable_key: ''
  });

  // Login mode: 'clerk' | 'code'
  const [authMode, setAuthMode] = useState('code');
  const [inviteCode, setInviteCode] = useState('');
  const [codeError, setCodeError] = useState('');
  const [clerkError, setClerkError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // 1. Initial backend auth config check & local session check
  useEffect(() => {
    const verifyInitialSession = async () => {
      try {
        const configRes = await fetch('/api/v1/auth/config');
        if (configRes.ok) {
          const cfg = await configRes.json();
          setAuthConfig(cfg);
          if (!cfg.auth_enabled) {
            setIsAuthenticated(true);
            setCheckingAuth(false);
            return;
          }
        }

        const existingToken = getAuthToken();
        if (existingToken) {
          const sessionRes = await authFetch('/api/v1/auth/session');
          if (sessionRes.ok) {
            setIsAuthenticated(true);
            setCheckingAuth(false);
            return;
          }
        }
      } catch (e) {
        console.error("Auth check error:", e);
      } finally {
        setCheckingAuth(false);
      }
    };

    verifyInitialSession();

    const handleAuthInvalid = () => {
      setIsAuthenticated(false);
    };
    window.addEventListener('aios-auth-invalid', handleAuthInvalid);
    return () => window.removeEventListener('aios-auth-invalid', handleAuthInvalid);
  }, []);

  // 2. Automatically sync Clerk session when signed in with Clerk
  useEffect(() => {
    if (!clerkLoaded || !isSignedIn || !clerkUser) return;

    const syncWithBackend = async () => {
      try {
        const clerkToken = await getToken();
        if (!clerkToken) {
          setClerkError('Clerk did not provide a verifiable session token.');
          return;
        }
        const res = await fetch('/api/v1/auth/clerk-sync', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            token: clerkToken
          })
        });

        const data = await res.json();
        if (res.ok && data.token) {
          setAuthSession(data.token, {
            email: data.email,
            role: data.role,
            fullName: clerkUser.fullName || clerkUser.firstName || 'Founder',
            imageUrl: clerkUser.imageUrl
          });
          window.dispatchEvent(new CustomEvent('aios-auth-success', { detail: data }));
          setClerkError('');
          setIsAuthenticated(true);
        } else {
          setClerkError(data.detail || "Zugriff verweigert. Dieser Account ist nicht autorisiert.");
        }
      } catch (err) {
        console.error("Clerk sync failed:", err);
        setClerkError("Verbindung zum AIOS Backend fehlgeschlagen.");
      }
    };

    syncWithBackend();
  }, [clerkLoaded, isSignedIn, clerkUser, getToken]);

  // 3. Handle Founder Passcode submission
  const handleVerifyInviteCode = async (e) => {
    e?.preventDefault();
    const codeToVerify = inviteCode.trim();
    if (!codeToVerify || isSubmitting) return;

    setCodeError('');
    setIsSubmitting(true);

    try {
      const res = await fetch('/api/v1/auth/verify-code', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          code: codeToVerify
        })
      });

      const data = await res.json();
      if (res.ok && data.token) {
        setAuthSession(data.token, { email: data.email, role: data.role, fullName: 'Founder' });
        window.dispatchEvent(new CustomEvent('aios-auth-success', { detail: data }));
        setIsAuthenticated(true);
      } else {
        setCodeError(data.detail || "Ungültiger Passcode oder Secret Key.");
      }
    } catch (err) {
      setCodeError("Verbindung zum Server fehlgeschlagen. Bitte erneut versuchen.");
    } finally {
      setIsSubmitting(false);
    }
  };

  // 4. Render loading spinner while checking local session
  if (checkingAuth) {
    return (
      <div className="min-h-screen bg-[#090d16] flex flex-col items-center justify-center text-slate-400">
        <div className="relative">
          <div className="w-16 h-16 rounded-2xl border-2 border-indigo-500/20 border-t-indigo-500 animate-spin" />
          <div className="absolute inset-0 flex items-center justify-center">
            <Sparkles className="w-6 h-6 text-indigo-400 animate-pulse" />
          </div>
        </div>
        <p className="mt-4 font-mono text-sm tracking-wide text-slate-500">AIOS_SECURITY_GATEWAY_INITIALIZING...</p>
      </div>
    );
  }

  // 5. Authenticated state: render protected app
  if (isAuthenticated) {
    return children;
  }

  // 6. Secure Login Screen
  return (
    <div className="min-h-screen bg-[#080c14] text-slate-100 flex flex-col items-center justify-center p-4 relative overflow-hidden font-sans">
      {/* Background Decorative Glows */}
      <div className="absolute -top-40 -left-40 w-96 h-96 bg-indigo-600/15 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-40 -right-40 w-96 h-96 bg-purple-600/15 rounded-full blur-3xl pointer-events-none" />

      {/* Main Glassmorphic Card */}
      <div className="max-w-md w-full bg-slate-900/80 border border-slate-800 backdrop-blur-2xl rounded-3xl p-8 shadow-2xl shadow-indigo-950/40 relative z-10">
        
        {/* Header Badge */}
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 flex items-center justify-center shadow-lg shadow-indigo-500/25">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white flex items-center gap-2">
                AIOS
                <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                  Founder Gateway
                </span>
              </h1>
              <p className="text-xs text-slate-400">Personal AI Operating System</p>
            </div>
          </div>
          <div className="flex items-center text-xs font-mono text-emerald-400 bg-emerald-950/40 border border-emerald-800/50 px-2.5 py-1 rounded-full">
            <ShieldCheck className="w-3.5 h-3.5 mr-1" />
            RESTRICTED
          </div>
        </div>

        {/* Tab Switcher */}
        <div className="grid grid-cols-2 gap-1 bg-slate-950/60 p-1 rounded-xl border border-slate-800 mb-6">
          <button
            type="button"
            onClick={() => setAuthMode('code')}
            className={`py-2 px-3 rounded-lg text-xs font-medium transition-all flex items-center justify-center space-x-1.5 ${
              authMode === 'code'
                ? 'bg-indigo-600 text-white shadow-md shadow-indigo-600/30 font-semibold'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Key className="w-3.5 h-3.5" />
            <span>Master Passkey</span>
          </button>
          <button
            type="button"
            onClick={() => setAuthMode('clerk')}
            className={`py-2 px-3 rounded-lg text-xs font-medium transition-all flex items-center justify-center space-x-1.5 ${
              authMode === 'clerk'
                ? 'bg-indigo-600 text-white shadow-md shadow-indigo-600/30 font-semibold'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <LogIn className="w-3.5 h-3.5" />
            <span>Google Login</span>
          </button>
        </div>

        {/* Mode 1: Founder Master Passkey */}
        {authMode === 'code' && (
          <form onSubmit={handleVerifyInviteCode} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Gründer Passkey / Secret Token
              </label>
              <div className="relative">
                <input
                  type="password"
                  value={inviteCode}
                  onChange={(e) => setInviteCode(e.target.value)}
                  placeholder="Passkey eingeben..."
                  className="w-full bg-slate-950/70 border border-slate-700/80 rounded-xl px-4 py-3 pl-10 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 font-mono transition-all"
                  autoFocus
                />
                <Lock className="w-4 h-4 text-slate-500 absolute left-3.5 top-3.5" />
              </div>
            </div>

            {codeError && (
              <div className="p-3 rounded-xl bg-red-950/40 border border-red-800/60 text-red-300 text-xs flex items-center space-x-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0 text-red-400" />
                <span>{codeError}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={isSubmitting || !inviteCode.trim()}
              className="w-full bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white font-medium py-3 px-4 rounded-xl text-sm transition-all flex items-center justify-center space-x-2 shadow-lg shadow-indigo-600/30 disabled:opacity-50 disabled:cursor-not-allowed group"
            >
              <span>{isSubmitting ? 'Authentifiziere...' : 'Dashboard entsperren'}</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-0.5 transition-transform" />
            </button>
          </form>
        )}

        {/* Mode 2: Clerk Google Sign-In */}
        {authMode === 'clerk' && (
          <div className="space-y-4">
            {clerkError && (
              <div className="p-3 rounded-xl bg-red-950/50 border border-red-800/70 text-red-300 text-xs flex flex-col space-y-2">
                <div className="flex items-center space-x-2">
                  <AlertCircle className="w-4 h-4 flex-shrink-0 text-red-400" />
                  <span className="font-semibold">Zugang verweigert</span>
                </div>
                <p className="text-[11px] leading-relaxed text-red-300/90">{clerkError}</p>
                {isSignedIn && (
                  <button
                    onClick={() => signOut()}
                    className="self-start mt-1 px-3 py-1 bg-red-900/60 hover:bg-red-900 text-red-200 rounded-lg text-[11px] transition-colors flex items-center space-x-1"
                  >
                    <LogOut className="w-3 h-3 mr-1" />
                    Mit anderem Account anmelden
                  </button>
                )}
              </div>
            )}

            <div className="flex justify-center clerk-container">
              <SignIn
                appearance={{
                  variables: {
                    colorPrimary: '#6366f1',
                    colorBackground: '#0b0f19',
                    colorInputBackground: '#131b2e',
                    colorInputText: '#ffffff',
                    colorText: '#e2e8f0',
                    colorTextSecondary: '#94a3b8',
                  },
                  elements: {
                    card: 'shadow-none border-0 bg-transparent p-0 w-full',
                    headerTitle: 'hidden',
                    headerSubtitle: 'hidden',
                    socialButtonsBlockButton: 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-100 rounded-xl',
                    formButtonPrimary: 'bg-indigo-600 hover:bg-indigo-500 rounded-xl',
                    footer: 'hidden'
                  }
                }}
              />
            </div>
          </div>
        )}

        {/* Footer info */}
        <div className="mt-8 pt-6 border-t border-slate-800/80 flex items-center justify-between text-[11px] text-slate-500 font-mono">
          <span>AIOS v0.1.0</span>
          <span>C1/C2/C3 STRICT AUTH</span>
        </div>
      </div>
    </div>
  );
}
