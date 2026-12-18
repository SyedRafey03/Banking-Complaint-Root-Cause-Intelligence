import React, { useCallback, useEffect, useState } from 'react';
import {
  Check,
  FileText,
  GitBranch,
  LayoutGrid,
  LogOut,
  Menu,
  Search,
  Settings,
  ShieldCheck,
  Upload,
  X,
} from 'lucide-react';
import { api, getAuthToken, setAuthToken, setOnUnauthorized } from './api/client';
import type { AuthUser, Cluster, CorrectiveAction, DashboardData, ThemeMode } from './types';
import { LandingPage } from './components/LandingPage';
import { AuthPage } from './components/AuthPage';
import { OverviewTab } from './components/OverviewTab';
import { CsvUploadTab } from './components/CsvUploadTab';
import { ComplaintsTab } from './components/ComplaintsTab';
import { ClustersTab } from './components/ClustersTab';
import { ActionsTab } from './components/ActionsTab';
import { SettingsTab } from './components/SettingsTab';

type ModuleId = 'overview' | 'upload' | 'complaints' | 'clusters' | 'actions' | 'settings';

const MODULE_META: Record<ModuleId, { title: string; subtitle: string }> = {
  overview: {
    title: 'Overview',
    subtitle: 'Complaint intelligence for the last 14 days',
  },
  upload: {
    title: 'Upload CSV',
    subtitle: 'Ingest complaint files to cluster issues and find root causes',
  },
  complaints: {
    title: 'Complaints',
    subtitle: 'Manage and review individual banking complaints',
  },
  clusters: {
    title: 'Root Causes',
    subtitle: 'Discovered complaint clusters and 5-Whys causal analysis',
  },
  actions: {
    title: 'Recommended Solution',
    subtitle: 'Process-level remediations and implementation status',
  },
  settings: {
    title: 'Settings',
    subtitle: 'Your profile and how BankIntel looks to you.',
  },
};

type AuthView = 'landing' | 'login' | 'signup';

function getAuthViewFromHash(): AuthView {
  if (typeof window === 'undefined') return 'landing';
  const h = window.location.hash.replace(/^#\/?/, '').toLowerCase();
  if (h === 'signin' || h === 'login') return 'login';
  if (h === 'signup') return 'signup';
  return 'landing';
}

export function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [authView, setAuthView] = useState<AuthView>(() => getAuthViewFromHash());
  const [theme, setTheme] = useState<ThemeMode>('light');

  const [activeModule, setActiveModule] = useState<ModuleId>('overview');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState('');

  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [actions, setActions] = useState<CorrectiveAction[]>([]);
  const [selectedClusterId, setSelectedClusterId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const navigateAuth = useCallback((nextView: AuthView) => {
    setAuthView(nextView);
    const targetHash =
      nextView === 'login' ? '#signin' : nextView === 'signup' ? '#signup' : '';
    const targetUrl = `${window.location.pathname}${window.location.search}${targetHash}`;
    if (window.location.hash !== targetHash) {
      window.history.pushState({ authView: nextView }, '', targetUrl);
    }
  }, []);

  useEffect(() => {
    const syncFromLocation = () => {
      setAuthView(getAuthViewFromHash());
    };
    window.addEventListener('popstate', syncFromLocation);
    window.addEventListener('hashchange', syncFromLocation);
    return () => {
      window.removeEventListener('popstate', syncFromLocation);
      window.removeEventListener('hashchange', syncFromLocation);
    };
  }, []);

  useEffect(() => {
    setOnUnauthorized(() => {
      setUser(null);
      setDashboard(null);
      setClusters([]);
      setActions([]);
    });

    const token = getAuthToken();
    if (!token) {
      setAuthChecking(false);
      return;
    }
    api
      .me()
      .then((res) => {
        setUser(res.user);
        setTheme(res.user.theme_mode === 'dark' ? 'dark' : 'light');
      })
      .catch(() => {
        setAuthToken(null);
        setUser(null);
      })
      .finally(() => setAuthChecking(false));
  }, []);

  const refreshAll = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      const [dashRes, cluRes, actRes] = await Promise.all([
        api.getDashboard(),
        api.getClusters(),
        api.getActions(),
      ]);
      setDashboard(dashRes);
      setClusters(cluRes.items);
      setActions(actRes.items);
      if (cluRes.items.length > 0) {
        setSelectedClusterId((prev) =>
          prev && cluRes.items.some((c) => c.id === prev) ? prev : cluRes.items[0].id
        );
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Unable to reach backend API');
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      setTheme(user.theme_mode === 'dark' ? 'dark' : 'light');
      refreshAll();
    }
  }, [user, refreshAll]);

  useEffect(() => {
    const useDark = Boolean(user && theme === 'dark');
    document.documentElement.classList.toggle('dark', useDark);
  }, [user, theme]);

  const handleThemeChange = async (nextMode: ThemeMode) => {
    setTheme(nextMode);
    const res = await api.updateProfile({ theme_mode: nextMode });
    setUser(res.user);
  };

  const handleSelectCluster = (clusterId: number) => {
    setSelectedClusterId(clusterId);
    setActiveModule('clusters');
    setSidebarOpen(false);
  };

  const handleSignOut = async () => {
    try {
      await api.logout();
    } catch {
      // ignore logout error
    }
    setAuthToken(null);
    setUser(null);
    navigateAuth('landing');
    setDashboard(null);
    setClusters([]);
    setActions([]);
    setActiveModule('overview');
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (globalSearch.trim()) {
      setActiveModule('complaints');
    }
  };

  if (authChecking) {
    return (
      <div className="min-h-screen bg-[#F7F6F2] flex items-center justify-center text-xs text-[#75726A]">
        Verifying session...
      </div>
    );
  }

  if (!user) {
    if (authView === 'landing') {
      return <LandingPage onOpenAuth={(mode) => navigateAuth(mode)} />;
    }
    return (
      <AuthPage
        initialMode={authView}
        onModeChange={(mode) => navigateAuth(mode)}
        onBackToHome={() => navigateAuth('landing')}
        onAuthenticated={(loggedInUser) => {
          window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}`);
          setUser(loggedInUser);
        }}
      />
    );
  }

  const workspaceNav: {
    id: ModuleId;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
  }[] = [
    { id: 'overview', label: 'Dashboard', icon: LayoutGrid },
    { id: 'upload', label: 'Upload CSV', icon: Upload },
    { id: 'complaints', label: 'Complaints', icon: FileText },
  ];

  const insightsNav: {
    id: ModuleId;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
  }[] = [
    { id: 'clusters', label: 'Root Causes', icon: GitBranch },
    { id: 'actions', label: 'Recommended Solution', icon: Check },
  ];

  const initials = user.full_name
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const renderNavButton = (item: {
    id: ModuleId;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
  }) => {
    const Icon = item.icon;
    const active = activeModule === item.id;
    return (
      <button
        key={item.id}
        onClick={() => {
          setActiveModule(item.id);
          setSidebarOpen(false);
        }}
        className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-[13px] font-medium text-left whitespace-nowrap transition-colors ${
          active
            ? 'bg-[#1C1B18] text-white dark:bg-[#1E5B45] dark:text-white'
            : 'text-[#5E5C54] hover:text-[#1C1B18] hover:bg-[#EFECE4]'
        }`}
      >
        <Icon className="w-4 h-4 shrink-0" />
        <span>{item.label}</span>
      </button>
    );
  };

  const meta = MODULE_META[activeModule];

  return (
    <div className="min-h-screen bg-[#F7F6F2] text-[#1C1B18] flex">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 bg-black/30 z-40 lg:hidden"
        />
      )}

      {/* Left Warm Editorial Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-50 w-60 bg-[#FAF9F6] border-r border-[#E6E4DC] flex flex-col justify-between transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="p-4">
          {/* Brand Logo */}
          <div className="flex items-center justify-between px-1.5 py-2 mb-5">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-[#165B43] flex items-center justify-center">
                <ShieldCheck className="w-4 h-4 text-white" />
              </div>
              <div>
                <div className="text-sm font-bold text-[#1C1B18] leading-tight">BankIntel</div>
                <div className="text-[11px] text-[#75726A] leading-tight">Root-Cause AI</div>
              </div>
            </div>
            <button
              onClick={() => setSidebarOpen(false)}
              className="lg:hidden text-[#75726A] hover:text-[#1C1B18]"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* WORKSPACE */}
          <div className="space-y-1">
            <div className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#8E8B82]">
              Workspace
            </div>
            {workspaceNav.map(renderNavButton)}
          </div>

          {/* INSIGHTS */}
          <div className="mt-6 space-y-1">
            <div className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#8E8B82]">
              Insights
            </div>
            {insightsNav.map(renderNavButton)}
          </div>
        </div>

        {/* Bottom Settings & Logout */}
        <div className="p-4 border-t border-[#ECEAE3] space-y-1">
          {renderNavButton({ id: 'settings', label: 'Settings', icon: Settings })}
          <button
            onClick={handleSignOut}
            className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-[13px] font-medium text-[#5E5C54] hover:text-[#A54120] hover:bg-[#FBECE6] transition-colors"
          >
            <LogOut className="w-4 h-4 shrink-0" />
            <span>Logout</span>
          </button>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Seamless Top Header */}
        <header className="px-6 sm:px-8 pt-6 pb-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg bg-white border border-[#E6E4DC] text-[#5E5C54]"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div>
              <h1 className="font-serif text-2xl sm:text-[26px] font-semibold tracking-tight text-[#1C1B18] leading-tight">
                {meta.title}
              </h1>
              <p className="text-xs text-[#75726A] mt-0.5">{meta.subtitle}</p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            <form onSubmit={handleSearchSubmit} className="hidden md:block">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-[#8E8B82] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  value={globalSearch}
                  onChange={(e) => setGlobalSearch(e.target.value)}
                  placeholder="Search complaints..."
                  className="w-64 bg-white border border-[#E6E4DC] focus:border-[#165B43] rounded-full pl-9 pr-4 py-1.5 text-xs text-[#1C1B18] placeholder-[#8E8B82] focus:outline-none transition-colors"
                />
              </div>
            </form>

            <div className="flex items-center gap-2.5">
              {user.avatar_data ? (
                <img
                  src={user.avatar_data}
                  alt={user.full_name}
                  className="w-8 h-8 rounded-full object-cover border border-[#E6E4DC]"
                />
              ) : (
                <div className="w-8 h-8 rounded-full bg-[#165B43] text-white text-xs font-semibold flex items-center justify-center">
                  {initials}
                </div>
              )}
              <div className="hidden sm:block text-left">
                <div className="text-xs font-semibold text-[#1C1B18] leading-tight">
                  {user.full_name}
                </div>
                <div className="text-[11px] text-[#75726A] font-mono leading-tight">
                  {user.employee_id || user.email}
                </div>
              </div>
            </div>
          </div>
        </header>

        {/* Page Content */}
        <main className="flex-1 px-6 sm:px-8 pb-8 max-w-[1360px] w-full">
          {error && (
            <div className="mb-4 p-3.5 rounded-xl bg-[#FBECE6] border border-[#F0C8B8] text-xs text-[#A54120] flex items-center justify-between">
              <span>API Error: {error}</span>
              <button
                onClick={refreshAll}
                className="px-2.5 py-1 rounded bg-white/70 hover:bg-white font-semibold"
              >
                Retry
              </button>
            </div>
          )}

          {activeModule === 'overview' && (
            <OverviewTab
              data={dashboard}
              loading={loading}
              onSelectCluster={handleSelectCluster}
              onNavigateModule={setActiveModule}
            />
          )}

          {activeModule === 'upload' && (
            <CsvUploadTab
              onAnalysisComplete={(firstClusterId) => {
                refreshAll();
                if (firstClusterId) {
                  handleSelectCluster(firstClusterId);
                }
              }}
            />
          )}

          {activeModule === 'complaints' && (
            <ComplaintsTab
              globalSearch={globalSearch}
              onRefreshAll={refreshAll}
              onSelectCluster={handleSelectCluster}
            />
          )}

          {activeModule === 'clusters' && (
            <ClustersTab
              clusters={clusters}
              selectedClusterId={selectedClusterId}
              onSelectCluster={setSelectedClusterId}
              onRefreshAll={refreshAll}
            />
          )}

          {activeModule === 'actions' && (
            <ActionsTab
              actions={actions}
              clusters={clusters}
              onRefresh={refreshAll}
              onSelectCluster={handleSelectCluster}
            />
          )}

          {activeModule === 'settings' && (
            <SettingsTab
              user={user}
              theme={theme}
              onUserUpdated={setUser}
              onThemeChange={handleThemeChange}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
