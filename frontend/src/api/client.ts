import type {
  ActionStatus,
  AuthUser,
  Cluster,
  ClusterStatus,
  Complaint,
  CorrectiveAction,
  CsvUploadResult,
  DashboardData,
  RootCauseAnalysis,
  ThemeMode,
} from '../types';

const TOKEN_KEY = 'bci_auth_token';

// Clear any legacy persistent token from localStorage so opening the app always starts at Login
if (typeof window !== 'undefined' && window.localStorage.getItem(TOKEN_KEY)) {
  window.localStorage.removeItem(TOKEN_KEY);
}

let onUnauthorizedHandler: (() => void) | null = null;

export function setOnUnauthorized(handler: () => void) {
  onUnauthorizedHandler = handler;
}

export function getAuthToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setAuthToken(token: string | null) {
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token);
  } else {
    sessionStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const res = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options?.headers || {}),
    },
    ...options,
  });
  if (res.status === 401 && !url.startsWith('/api/auth/')) {
    setAuthToken(null);
    onUnauthorizedHandler?.();
  }
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (Array.isArray(data?.detail)) {
        message = data.detail
          .map((d: { msg?: string }) => d?.msg || JSON.stringify(d))
          .join('; ');
      } else if (data?.detail) {
        message = String(data.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

async function downloadAuthenticatedFile(url: string, fallbackName: string) {
  const token = getAuthToken();
  const res = await fetch(url, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error(`Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objUrl;
  a.download = fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

export const api = {
  signup: (payload: {
    employee_id: string;
    full_name: string;
    email: string;
    role?: string;
    password: string;
  }) =>
    request<{ token: string; user: AuthUser }>('/api/auth/signup', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (payload: { identifier: string; password: string }) =>
    request<{ token: string; user: AuthUser }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  me: () => request<{ user: AuthUser }>('/api/auth/me'),

  updateProfile: (payload: {
    full_name?: string;
    avatar_data?: string;
    clear_avatar?: boolean;
    theme_mode?: ThemeMode;
  }) =>
    request<{ user: AuthUser }>('/api/auth/profile', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  logout: () =>
    request<{ status: string }>('/api/auth/logout', {
      method: 'POST',
    }),

  getDashboard: () => request<DashboardData>('/api/dashboard'),

  getClusters: () => request<{ items: Cluster[] }>('/api/clusters'),

  getClusterDetail: (clusterId: number) =>
    request<{
      cluster: Cluster;
      root_cause: RootCauseAnalysis | null;
      actions: CorrectiveAction[];
      complaints: Complaint[];
    }>(`/api/clusters/${clusterId}`),

  updateClusterStatus: (
    clusterId: number,
    status: ClusterStatus,
    solvedReasonIndex?: number | null
  ) =>
    request<{ cluster: Cluster }>(`/api/clusters/${clusterId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({
        status,
        solved_reason_index: solvedReasonIndex ?? null,
      }),
    }),

  getComplaints: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    return request<{ total: number; limit: number; offset: number; items: Complaint[] }>(
      `/api/complaints?${qs.toString()}`
    );
  },

  createComplaint: (payload: {
    channel: string;
    product_line: string;
    region: string;
    customer_segment: string;
    raw_text: string;
  }) =>
    request<{ complaint: Complaint; ingestion: unknown }>('/api/complaints', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteComplaint: (complaintId: number) =>
    request<{ deleted: boolean; id: number }>(`/api/complaints/${complaintId}`, {
      method: 'DELETE',
    }),

  deleteAllComplaints: () =>
    request<{ deleted_count: number }>('/api/complaints', {
      method: 'DELETE',
    }),

  uploadComplaintsFile: async (
    file: File,
    recluster = true,
    mode: 'append' | 'replace' = 'replace'
  ): Promise<CsvUploadResult> => {
    const token = getAuthToken();
    const form = new FormData();
    form.append('file', file);
    form.append('recluster', String(recluster));
    form.append('mode', mode);
    const res = await fetch('/api/complaints/upload', {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    });
    if (res.status === 401) {
      setAuthToken(null);
      onUnauthorizedHandler?.();
    }
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || `Upload failed (${res.status})`);
    }
    return res.json() as Promise<CsvUploadResult>;
  },

  downloadSampleCsv: () =>
    downloadAuthenticatedFile('/api/complaints/sample-csv', 'banking_complaints_sample.csv'),

  exportActionsCsv: () =>
    downloadAuthenticatedFile('/api/actions/export', 'corrective_actions_report.csv'),

  getActions: (params: Record<string, string | number | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    return request<{ items: CorrectiveAction[] }>(`/api/actions?${qs.toString()}`);
  },

  createAction: (payload: {
    cluster_id: number;
    root_cause_id?: number | null;
    title: string;
    description: string;
    action_type: string;
    owner_department: string;
    priority: 'P0-Immediate' | 'P1-High' | 'P2-Medium' | 'P3-Low';
    target_due_date: string;
    estimated_reduction_pct: number;
    kpi_metric: string;
  }) =>
    request<{ action: CorrectiveAction }>('/api/actions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateAction: (
    actionId: number,
    payload: {
      status?: ActionStatus;
      priority?: string;
      owner_department?: string;
      target_due_date?: string;
      impact_notes?: string;
    }
  ) =>
    request<{ action: CorrectiveAction }>(`/api/actions/${actionId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
};
