import React from 'react';
import { ShieldCheck } from 'lucide-react';

interface LandingPageProps {
  onOpenAuth: (mode: 'login' | 'signup') => void;
}

export const LandingPage: React.FC<LandingPageProps> = ({ onOpenAuth }) => {
  return (
    <div
      style={{
        background:
          'radial-gradient(ellipse at 50% 42%, #19543D 0%, #103D2B 58%, #0C3022 100%)',
      }}
      className="min-h-screen w-full flex flex-col text-white"
    >
      {/* Top Bar */}
      <header className="px-6 sm:px-14 pt-7 flex items-center justify-between gap-4">
        <div className="inline-flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[#B4E3C5] flex items-center justify-center">
            <ShieldCheck className="w-4 h-4 text-[#0E3627]" />
          </div>
          <span className="text-base font-bold tracking-tight text-white">BankIntel</span>
        </div>

        <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-[#9BC4AD]">
          Authorized Employees Only
        </span>
      </header>

      {/* Center Hero */}
      <main className="flex-1 flex flex-col items-center justify-center text-center px-6 pb-12">
        <div className="font-mono text-[11px] uppercase tracking-[0.18em] text-[#9BC4AD] mb-5">
          Root-Cause AI for Banking Operations
        </div>

        <h1 className="text-4xl sm:text-[56px] font-extrabold tracking-tight text-white leading-[1.06] max-w-3xl">
          Find the one cause
          <br />
          behind a thousand
          <br />
          complaints.
        </h1>

        <p className="text-sm sm:text-[15px] text-[#D3E8DC] max-w-md mt-6 leading-relaxed">
          Cluster every complaint, ask why five times and track the fix until it holds.
        </p>

        <div className="mt-9 flex flex-wrap items-center justify-center gap-6">
          <button
            type="button"
            onClick={() => onOpenAuth('login')}
            className="px-7 py-3.5 rounded-full bg-[#B4E3C5] hover:bg-[#C6EDD4] text-[#0E3627] text-sm font-semibold transition-colors shadow-sm"
          >
            Sign in to dashboard
          </button>

          <button
            type="button"
            onClick={() => onOpenAuth('signup')}
            className="text-sm font-semibold text-white underline underline-offset-4 decoration-white/75 hover:text-[#B4E3C5] hover:decoration-[#B4E3C5] transition-colors"
          >
            New here? Sign up
          </button>
        </div>
      </main>
    </div>
  );
};
