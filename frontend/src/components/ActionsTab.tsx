import React, { useMemo, useState } from 'react';
import { X } from 'lucide-react';
import { api } from '../api/client';
import type { ActionStatus, Cluster, CorrectiveAction } from '../types';

interface ActionsTabProps {
  actions: CorrectiveAction[];
  clusters: Cluster[];
  onRefresh: () => void;
  onSelectCluster: (clusterId: number) => void;
}

const STATUSES: ActionStatus[] = ['Proposed', 'Solved', 'In Progress'];

const STATUS_SELECT_STYLES: Record<string, string> = {
  Solved: 'bg-[#E6F4EC] border-[#7EC29A] text-[#165B3A]',
  'In Progress': 'bg-[#EBF3FA] border-[#A7C7E7] text-[#1D4E89]',
  Proposed: 'bg-white border-[#E6E4DC] text-[#1C1B18]',
};

export const ActionsTab: React.FC<ActionsTabProps> = ({
  actions,
  clusters,
  onRefresh,
  onSelectCluster,
}) => {
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [saving, setSaving] = useState(false);
  const [pendingStatuses, setPendingStatuses] = useState<Record<number, ActionStatus>>({});

  const [form, setForm] = useState({
    cluster_id: clusters[0]?.id || 1,
    title: '',
    description: '',
    action_type: 'System Fix',
    owner_department: 'IT / Core Engineering',
    priority: 'P1-High' as 'P0-Immediate' | 'P1-High' | 'P2-Medium' | 'P3-Low',
    target_due_date: new Date(Date.now() + 10 * 86400000).toISOString().slice(0, 10),
    estimated_reduction_pct: 40,
    kpi_metric: 'Repeat complaint volume per week',
  });

  const filtered = useMemo(() => {
    return actions.filter((a) => {
      if (statusFilter && a.status !== statusFilter) return false;
      if (priorityFilter && a.priority !== priorityFilter) return false;
      return true;
    });
  }, [actions, statusFilter, priorityFilter]);

  const handleStatusChange = async (actionId: number, status: ActionStatus) => {
    setPendingStatuses((prev) => ({ ...prev, [actionId]: status }));
    try {
      await api.updateAction(actionId, { status });
      await onRefresh();
    } finally {
      setPendingStatuses((prev) => {
        const next = { ...prev };
        delete next[actionId];
        return next;
      });
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.createAction({
        ...form,
        cluster_id: Number(form.cluster_id),
        estimated_reduction_pct: Number(form.estimated_reduction_pct),
      });
      setShowCreateModal(false);
      setForm({ ...form, title: '', description: '' });
      onRefresh();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <div className="bg-white border border-[#E6E4DC] rounded-xl p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="text-xs bg-white border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
          >
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="text-xs bg-white border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
          >
            <option value="">All priorities</option>
            <option value="P0-Immediate">P0-Immediate</option>
            <option value="P1-High">P1-High</option>
            <option value="P2-Medium">P2-Medium</option>
            <option value="P3-Low">P3-Low</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => api.exportActionsCsv()}
            className="px-3.5 py-2 rounded-lg bg-white hover:bg-[#FAF9F6] border border-[#E6E4DC] text-xs font-medium text-[#1C1B18]"
          >
            Export CSV
          </button>
          {clusters.length > 0 && (
            <button
              onClick={() => {
                setForm((prev) => ({ ...prev, cluster_id: clusters[0]?.id || prev.cluster_id }));
                setShowCreateModal(true);
              }}
              className="px-4 py-2 rounded-lg bg-[#1E5B45] hover:bg-[#174836] text-xs font-semibold text-white"
            >
              New action
            </button>
          )}
        </div>
      </div>

      {/* Table */}
      <div className="bg-white border border-[#E6E4DC] rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#FAF9F6] border-b border-[#ECEAE3] text-[10px] uppercase tracking-wider text-[#8E8B82]">
              <tr>
                <th className="py-3 px-5 font-semibold">Corrective Action</th>
                <th className="py-3 px-3 font-semibold">Cluster</th>
                <th className="py-3 px-3 font-semibold">Owner</th>
                <th className="py-3 px-3 font-semibold">Priority</th>
                <th className="py-3 px-3 font-semibold">Target</th>
                <th className="py-3 px-5 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F0EFE9]">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-[#8E8B82]">
                    No corrective actions found. Upload complaints or run analysis to generate
                    recommendations.
                  </td>
                </tr>
              ) : (
                filtered.map((a) => (
                  <tr key={a.id} className="hover:bg-[#FAF9F6] align-top">
                    <td className="py-4 px-5 max-w-md">
                      <div className="flex items-start gap-2.5 mb-1">
                        <span className="font-mono text-[11px] font-semibold text-[#1E5B45] shrink-0 pt-0.5">
                          {a.action_code}
                        </span>
                        <span className="font-semibold text-[#1C1B18] leading-snug">{a.title}</span>
                      </div>
                      <p className="text-[#75726A] leading-relaxed">{a.description}</p>
                    </td>
                    <td className="py-4 px-3 whitespace-nowrap">
                      {a.cluster_code ? (
                        <button
                          onClick={() => onSelectCluster(a.cluster_id)}
                          className="font-mono text-xs font-semibold text-[#1E5B45] hover:underline"
                        >
                          {a.cluster_code}
                        </button>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-4 px-3 whitespace-nowrap">
                      <div className="font-semibold text-[#1C1B18]">{a.owner_department}</div>
                      <div className="text-[11px] text-[#8E8B82] mt-0.5">{a.action_type}</div>
                    </td>
                    <td className="py-4 px-3 whitespace-nowrap">
                      <span
                        className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-medium ${
                          a.priority === 'P0-Immediate'
                            ? 'bg-[#FBECE6] text-[#A54120]'
                            : a.priority === 'P1-High'
                            ? 'bg-[#FAF0D8] text-[#8F6510]'
                            : 'bg-[#F4F3EE] text-[#5E5C54]'
                        }`}
                      >
                        {a.priority.replace('-', ' · ')}
                      </span>
                    </td>
                    <td className="py-4 px-3 whitespace-nowrap font-mono text-[#5E5C54]">
                      {a.target_due_date}
                    </td>
                    <td className="py-4 px-5 whitespace-nowrap">
                      {(() => {
                        const currentStatus = pendingStatuses[a.id] ?? a.status;
                        const statusStyle =
                          STATUS_SELECT_STYLES[currentStatus] ?? STATUS_SELECT_STYLES.Proposed;
                        return (
                          <select
                            value={currentStatus}
                            onChange={(e) => handleStatusChange(a.id, e.target.value as ActionStatus)}
                            className={`text-xs border rounded-lg px-2.5 py-1.5 font-medium transition-colors focus:outline-none ${statusStyle}`}
                          >
                            {STATUSES.map((s) => (
                              <option key={s} value={s} className="bg-white text-[#1C1B18]">
                                {s}
                              </option>
                            ))}
                          </select>
                        );
                      })()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create Action Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <form
            onSubmit={handleCreate}
            className="bg-white border border-[#E6E4DC] rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-lg"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-lg font-semibold text-[#1C1B18]">
                Create Corrective Action
              </h3>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="text-[#8E8B82] hover:text-[#1C1B18]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-[#5E5C54] font-medium mb-1">Cluster</label>
                <select
                  value={form.cluster_id}
                  onChange={(e) => setForm({ ...form, cluster_id: Number(e.target.value) })}
                  className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
                >
                  {clusters.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.cluster_code}: {c.title}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[#5E5C54] font-medium mb-1">Title</label>
                <input
                  required
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
                />
              </div>
              <div>
                <label className="block text-[#5E5C54] font-medium mb-1">Description</label>
                <textarea
                  required
                  rows={3}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[#5E5C54] font-medium mb-1">Owner Department</label>
                  <input
                    required
                    value={form.owner_department}
                    onChange={(e) => setForm({ ...form, owner_department: e.target.value })}
                    className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
                  />
                </div>
                <div>
                  <label className="block text-[#5E5C54] font-medium mb-1">Priority</label>
                  <select
                    value={form.priority}
                    onChange={(e) =>
                      setForm({ ...form, priority: e.target.value as typeof form.priority })
                    }
                    className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
                  >
                    <option value="P0-Immediate">P0-Immediate</option>
                    <option value="P1-High">P1-High</option>
                    <option value="P2-Medium">P2-Medium</option>
                    <option value="P3-Low">P3-Low</option>
                  </select>
                </div>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="px-3.5 py-2 rounded-lg bg-[#F4F3EE] text-xs text-[#1C1B18] font-medium"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="px-4 py-2 rounded-lg bg-[#1E5B45] hover:bg-[#174836] text-xs font-semibold text-white"
              >
                {saving ? 'Saving...' : 'Create Action'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
