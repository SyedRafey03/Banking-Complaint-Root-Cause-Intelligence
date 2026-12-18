import React, { useEffect, useState } from 'react';
import { ShieldCheck } from 'lucide-react';
import { api, setAuthToken } from '../api/client';
import type { AuthUser } from '../types';

interface AuthPageProps {
  initialMode?: 'login' | 'signup';
  onModeChange?: (mode: 'login' | 'signup') => void;
  onBackToHome?: () => void;
  onAuthenticated: (user: AuthUser) => void;
}

export const AuthPage: React.FC<AuthPageProps> = ({
  initialMode = 'login',
  onModeChange,
  onBackToHome,
  onAuthenticated,
}) => {
  const [mode, setMode] = useState<'login' | 'signup'>(initialMode);

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);

  const [employeeId, setEmployeeId] = useState('');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showSignupPass, setShowSignupPass] = useState(false);

  const [identifier, setIdentifier] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  const [showLoginPass, setShowLoginPass] = useState(false);
  const [rememberDevice, setRememberDevice] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfoMsg(null);
    setLoading(true);
    try {
      if (mode === 'signup') {
        const res = await api.signup({
          employee_id: employeeId.trim().toUpperCase(),
          full_name: fullName.trim(),
          email: email.trim(),
          password,
        });
        setIdentifier(res.user.employee_id || res.user.email);
        setLoginPassword('');
        setEmployeeId('');
        setFullName('');
        setEmail('');
        setPassword('');
        setMode('login');
        onModeChange?.('login');
        setInfoMsg(
          `Account created for ${res.user.full_name} (${res.user.employee_id}). Please sign in to open the dashboard.`
        );
      } else {
        const res = await api.login({ identifier: identifier.trim(), password: loginPassword });
        setAuthToken(res.token);
        onAuthenticated(res.user);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen w-full bg-[#FAFBF9] text-[#111815] overflow-hidden flex flex-col">
      {/* Subtle Top-Right Decorative Rings & Mint Circle */}
      <div className="pointer-events-none absolute -top-24 -right-24 w-[420px] h-[420px] rounded-full border border-[#EAEFEA] flex items-center justify-center">
        <div className="w-[310px] h-[310px] rounded-full border border-[#EAEFEA] flex items-center justify-center">
          <div className="w-[200px] h-[200px] rounded-full border border-[#EAEFEA] flex items-center justify-center">
            <div className="w-[108px] h-[108px] rounded-full bg-[#E1F4EA]" />
          </div>
        </div>
      </div>

      {/* Subtle Bottom-Left Decorative Rings */}
      <div className="pointer-events-none absolute -bottom-36 -left-36 w-[360px] h-[360px] rounded-full border border-[#ECEFE9] flex items-center justify-center">
        <div className="w-[250px] h-[250px] rounded-full border border-[#ECEFE9]" />
      </div>

      {/* Top Navigation */}
      <header className="relative z-10 px-6 sm:px-14 pt-7 flex items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => onBackToHome?.()}
          className="inline-flex items-center gap-2.5 text-left hover:opacity-85 transition-opacity"
        >
          <div className="w-8 h-8 rounded-lg bg-[#164B38] flex items-center justify-center">
            <ShieldCheck className="w-4 h-4 text-white" />
          </div>
          <span className="text-base font-bold tracking-tight text-[#111815]">BankIntel</span>
        </button>

        {onBackToHome && (
          <button
            type="button"
            onClick={onBackToHome}
            className="text-xs font-semibold text-[#165B43] hover:text-[#113D2D] transition-colors"
          >
            ← Back
          </button>
        )}
      </header>

      {/* Centered Minimal Form */}
      <main className="relative z-10 flex-1 flex items-center justify-center px-6 py-10">
        <div className="w-full max-w-[460px]">
          {/* Tabs */}
          <div className="flex items-center gap-7 border-b border-[#E3E7E4] mb-8">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                onModeChange?.('login');
                setError(null);
              }}
              className={`pb-3 text-sm border-b-2 -mb-px transition-colors ${
                mode === 'login'
                  ? 'border-[#164B38] text-[#111815] font-semibold'
                  : 'border-transparent text-[#7A847F] hover:text-[#111815] font-medium'
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('signup');
                onModeChange?.('signup');
                setError(null);
                setInfoMsg(null);
              }}
              className={`pb-3 text-sm border-b-2 -mb-px transition-colors ${
                mode === 'signup'
                  ? 'border-[#164B38] text-[#111815] font-semibold'
                  : 'border-transparent text-[#7A847F] hover:text-[#111815] font-medium'
              }`}
            >
              Sign up
            </button>
          </div>

          <div className="font-mono text-[11px] uppercase tracking-[0.16em] text-[#5F6C65] mb-2">
            Authorized Employees Only
          </div>

          <h1 className="text-[32px] font-bold tracking-tight text-[#111815] leading-tight">
            {mode === 'login' ? 'Welcome back' : 'Create your account'}
          </h1>
          <p className="text-sm text-[#6B7670] mt-1.5 mb-8">
            {mode === 'login'
              ? 'Sign in with your Employee ID to open the dashboard.'
              : 'Register once with your authorized Employee ID.'}
          </p>

          {infoMsg && (
            <div className="mb-5 p-3.5 rounded-lg bg-[#EAF4EE] border border-[#C6E2D1] text-sm text-[#164B38]">
              {infoMsg}
            </div>
          )}

          {error && (
            <div className="mb-5 p-3.5 rounded-lg bg-[#FBECE6] border border-[#F0C8B8] text-sm text-[#A54120]">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-6 text-sm">
            {mode === 'signup' ? (
              <>
                <div>
                  <label className="block text-[#111815] font-medium mb-1.5">Full name</label>
                  <input
                    required
                    minLength={2}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Enter your full name"
                    className="w-full bg-transparent border-b border-[#C6CDC9] focus:border-[#164B38] py-2.5 text-[15px] text-[#111815] placeholder:text-[#96A09B] focus:outline-none rounded-none transition-colors"
                  />
                </div>

                <div>
                  <label className="block text-[#111815] font-medium mb-1.5">Work email</label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@bank.com"
                    className="w-full bg-transparent border-b border-[#C6CDC9] focus:border-[#164B38] py-2.5 text-[15px] text-[#111815] placeholder:text-[#96A09B] focus:outline-none rounded-none transition-colors"
                  />
                </div>

                <div>
                  <label className="block text-[#111815] font-medium mb-1.5">Employee ID</label>
                  <input
                    required
                    minLength={4}
                    value={employeeId}
                    onChange={(e) => setEmployeeId(e.target.value.toUpperCase())}
                    placeholder="e.g. EMP10234"
                    className="w-full bg-transparent border-b border-[#C6CDC9] focus:border-[#164B38] py-2.5 text-[15px] text-[#111815] uppercase font-mono placeholder:normal-case placeholder:font-sans placeholder:text-[#96A09B] focus:outline-none rounded-none transition-colors"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="block text-[#111815] font-medium">Password</label>
                    <button
                      type="button"
                      onClick={() => setShowSignupPass((v) => !v)}
                      tabIndex={-1}
                      className="text-[13px] font-semibold text-[#165B43] hover:text-[#113D2D]"
                    >
                      {showSignupPass ? 'Hide' : 'Show'}
                    </button>
                  </div>
                  <input
                    type={showSignupPass ? 'text' : 'password'}
                    required
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="w-full bg-transparent border-b border-[#C6CDC9] focus:border-[#164B38] py-2.5 text-[15px] text-[#111815] placeholder:text-[#96A09B] focus:outline-none rounded-none transition-colors"
                  />
                  <p className="text-xs text-[#7A847F] mt-2">
                    Use at least 6 characters. Only approved Employee IDs can register.
                  </p>
                </div>
              </>
            ) : (
              <>
                <div>
                  <label className="block text-[#111815] font-medium mb-1.5">Employee ID</label>
                  <input
                    required
                    minLength={4}
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value.toUpperCase())}
                    placeholder="e.g. EMP10234"
                    className="w-full bg-transparent border-b border-[#C6CDC9] focus:border-[#164B38] py-2.5 text-[15px] text-[#111815] uppercase font-mono placeholder:normal-case placeholder:font-sans placeholder:text-[#96A09B] focus:outline-none rounded-none transition-colors"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="block text-[#111815] font-medium">Password</label>
                    <button
                      type="button"
                      onClick={() => setShowLoginPass((v) => !v)}
                      tabIndex={-1}
                      className="text-[13px] font-semibold text-[#165B43] hover:text-[#113D2D]"
                    >
                      {showLoginPass ? 'Hide' : 'Show'}
                    </button>
                  </div>
                  <input
                    type={showLoginPass ? 'text' : 'password'}
                    required
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="w-full bg-transparent border-b border-[#C6CDC9] focus:border-[#164B38] py-2.5 text-[15px] text-[#111815] placeholder:text-[#96A09B] focus:outline-none rounded-none transition-colors"
                  />
                </div>

                <div className="flex items-center justify-between pt-0.5">
                  <label className="inline-flex items-center gap-2 text-[13px] text-[#4F5A54] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={rememberDevice}
                      onChange={(e) => setRememberDevice(e.target.checked)}
                      className="w-4 h-4 rounded border-[#C6CDC9] accent-[#164B38]"
                    />
                    Remember this device
                  </label>

                  <button
                    type="button"
                    onClick={() =>
                      setInfoMsg(
                        'Please contact your Banking Operations Administrator to reset your Employee ID password.'
                      )
                    }
                    className="text-[13px] font-medium text-[#164B38] underline hover:text-[#113D2D]"
                  >
                    Forgot password?
                  </button>
                </div>
              </>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3.5 rounded-lg bg-[#164B38] hover:bg-[#113D2D] disabled:opacity-50 text-sm font-semibold text-white transition-colors mt-2"
            >
              {loading
                ? 'Please wait...'
                : mode === 'login'
                ? 'Sign in to dashboard'
                : 'Create account'}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
};
