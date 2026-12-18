import React, { useCallback, useEffect, useState } from 'react';
import { Search, X } from 'lucide-react';
import { api } from '../api/client';
import type { Complaint } from '../types';

interface ComplaintsTabProps {
  globalSearch?: string;
  onRefreshAll: () => void;
  onSelectCluster: (clusterId: number) => void;
}

export const ComplaintsTab: React.FC<ComplaintsTabProps> = ({
  globalSearch = '',
  onRefreshAll,
  onSelectCluster,
}) => {
  const [items, setItems] = useState<Complaint[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState(globalSearch);
  const [product, setProduct] = useState('');
  const [severity, setSeverity] = useState('');
  const [pageSize, setPageSize] = useState<number>(100);
  const [page, setPage] = useState<number>(0);
  const [loading, setLoading] = useState(false);
  const [showNewModal, setShowNewModal] = useState(false);
  const [confirmDeleteAll, setConfirmDeleteAll] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [deletingAll, setDeletingAll] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const [newForm, setNewForm] = useState({
    channel: 'Mobile App',
    product_line: 'Digital Banking',
    region: 'West',
    customer_segment: 'Retail',
    raw_text: '',
  });

  useEffect(() => {
    if (globalSearch !== undefined) {
      setSearch(globalSearch);
    }
  }, [globalSearch]);

  useEffect(() => {
    setPage(0);
  }, [search, product, severity, pageSize]);

  const fetchComplaints = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getComplaints({
        search,
        product_line: product,
        severity,
        limit: pageSize,
        offset: page * pageSize,
      });
      setItems(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  }, [search, product, severity, pageSize, page]);

  useEffect(() => {
    fetchComplaints();
  }, [fetchComplaints]);

  const handleSubmitSingle = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const trimmed = newForm.raw_text.trim();
    if (trimmed.length < 4) {
      setFormError('Please enter at least 4 characters for the complaint narrative.');
      return;
    }
    setSubmitting(true);
    setFeedback(null);
    setActionError(null);
    try {
      const res = await api.createComplaint({ ...newForm, raw_text: trimmed });
      setShowNewModal(false);
      setNewForm({ ...newForm, raw_text: '' });
      setFeedback(
        `Saved ${res.complaint.external_ref} (${res.complaint.severity}${
          res.complaint.cluster_code ? ` → ${res.complaint.cluster_code}` : ''
        }).`
      );
      await fetchComplaints();
      onRefreshAll();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Failed to save complaint.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteOne = async (complaint: Complaint) => {
    setDeletingId(complaint.id);
    setFeedback(null);
    setActionError(null);
    try {
      await api.deleteComplaint(complaint.id);
      setFeedback(`Deleted complaint ${complaint.external_ref}.`);
      await fetchComplaints();
      onRefreshAll();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to delete complaint.');
    } finally {
      setDeletingId(null);
    }
  };

  const handleDeleteAll = async () => {
    setDeletingAll(true);
    setFeedback(null);
    setActionError(null);
    try {
      const res = await api.deleteAllComplaints();
      setConfirmDeleteAll(false);
      setFeedback(`Removed all ${res.deleted_count} complaints from your portal.`);
      await fetchComplaints();
      onRefreshAll();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to delete complaints.');
      setConfirmDeleteAll(false);
    } finally {
      setDeletingAll(false);
    }
  };

  return (
    <div className="space-y-4">
      {actionError && (
        <div className="p-3 rounded-xl bg-[#FBECE6] border border-[#F0C8B8] text-xs text-[#A54120] flex items-center justify-between">
          <span>{actionError}</span>
          <button onClick={() => setActionError(null)} className="text-[#A54120]">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}
      {feedback && (
        <div className="p-3 rounded-xl bg-[#EAF4EE] border border-[#C6E2D1] text-xs text-[#1E5B45] flex items-center justify-between">
          <span>{feedback}</span>
          <button onClick={() => setFeedback(null)} className="text-[#1E5B45]">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Clean Filter Bar */}
      <div className="bg-white border border-[#E6E4DC] rounded-xl p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 flex-1">
          <div className="relative flex-1 min-w-[200px] max-w-xs">
            <Search className="w-3.5 h-3.5 text-[#8E8B82] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search narrative or reference ID..."
              className="w-full text-xs bg-white border border-[#E6E4DC] rounded-lg pl-8 pr-3 py-2 text-[#1C1B18] placeholder-[#8E8B82] focus:outline-none focus:border-[#1E5B45]"
            />
          </div>

          <select
            value={product}
            onChange={(e) => setProduct(e.target.value)}
            className="text-xs bg-white border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
          >
            <option value="">All categories</option>
            <option value="Digital Banking">Digital Banking</option>
            <option value="Checking & Savings">Checking &amp; Savings</option>
            <option value="Credit Card">Credit Card</option>
            <option value="Mortgage">Mortgage</option>
            <option value="Wire & ACH Transfers">Wire &amp; ACH Transfers</option>
            <option value="Personal Loan">Personal Loan</option>
          </select>

          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="text-xs bg-white border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
          >
            <option value="">All severities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          {total > 0 && (
            <button
              type="button"
              onClick={() => setConfirmDeleteAll(true)}
              className="px-3.5 py-2 rounded-lg bg-white hover:bg-[#FBECE6] border border-[#E6E4DC] text-xs font-medium text-[#1C1B18] hover:text-[#A54120] transition-colors"
            >
              Delete all
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              setFormError(null);
              setShowNewModal(true);
            }}
            className="px-4 py-2 rounded-lg bg-[#1E5B45] hover:bg-[#174836] text-xs font-semibold text-white"
          >
            Log complaint
          </button>
        </div>
      </div>

      {/* Ledger Table */}
      <div className="bg-white border border-[#E6E4DC] rounded-xl overflow-hidden">
        <div className="px-5 py-3 border-b border-[#ECEAE3] flex flex-wrap items-center justify-between gap-2 text-xs text-[#75726A]">
          <span>
            Showing{' '}
            {total === 0
              ? '0'
              : `${page * pageSize + 1}–${Math.min(total, page * pageSize + items.length)}`}{' '}
            of {total} complaints
          </span>
          <div className="flex items-center gap-2.5">
            {loading && <span className="text-[#1E5B45]">Loading...</span>}
            <select
              value={pageSize}
              onChange={(e) => setPageSize(Number(e.target.value))}
              className="text-xs bg-white border border-[#E6E4DC] rounded-lg px-2 py-1 text-[#1C1B18]"
            >
              <option value={50}>50 / page</option>
              <option value={100}>100 / page</option>
              <option value={500}>500 / page</option>
              <option value={2000}>Show all</option>
            </select>
            {total > pageSize && (
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  className="px-2.5 py-1 rounded-lg border border-[#E6E4DC] bg-white hover:bg-[#FAF9F6] disabled:opacity-40 text-[#1C1B18] font-medium"
                >
                  Prev
                </button>
                <span className="tabular-nums text-[11px]">
                  {page + 1} / {Math.max(1, Math.ceil(total / pageSize))}
                </span>
                <button
                  type="button"
                  disabled={(page + 1) * pageSize >= total}
                  onClick={() => setPage((p) => p + 1)}
                  className="px-2.5 py-1 rounded-lg border border-[#E6E4DC] bg-white hover:bg-[#FAF9F6] disabled:opacity-40 text-[#1C1B18] font-medium"
                >
                  Next
                </button>
              </div>
            )}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#FAF9F6] border-b border-[#ECEAE3] text-[10px] uppercase tracking-wider text-[#8E8B82]">
              <tr>
                <th className="py-3 px-5 font-semibold">Reference</th>
                <th className="py-3 px-3 font-semibold">Category</th>
                <th className="py-3 px-3 font-semibold">Narrative</th>
                <th className="py-3 px-3 font-semibold">Severity</th>
                <th className="py-3 px-3 font-semibold">Cluster</th>
                <th className="py-3 px-5 font-semibold text-right">Remove</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F0EFE9]">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-[#8E8B82]">
                    No complaints yet. Click <strong>Log complaint</strong> or use{' '}
                    <strong>Upload CSV</strong> from the sidebar.
                  </td>
                </tr>
              ) : (
                items.map((c) => (
                  <tr key={c.id} className="hover:bg-[#FAF9F6] align-top">
                    <td className="py-3.5 px-5 whitespace-nowrap">
                      <div className="font-mono font-semibold text-[#1E5B45]">{c.external_ref}</div>
                      <div className="text-[11px] text-[#8E8B82] mt-0.5">
                        {c.received_at.slice(0, 10)}
                      </div>
                    </td>
                    <td className="py-3.5 px-3 whitespace-nowrap">
                      <div className="font-semibold text-[#1C1B18]">{c.product_line}</div>
                      <div className="text-[11px] text-[#8E8B82] mt-0.5">
                        {c.channel} · {c.region}
                      </div>
                    </td>
                    <td className="py-3.5 px-3 max-w-xl text-[#3E3C36] leading-relaxed">
                      {c.raw_text}
                    </td>
                    <td className="py-3.5 px-3 whitespace-nowrap">
                      <span
                        className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-medium ${
                          c.severity === 'Critical'
                            ? 'bg-[#FBECE6] text-[#A54120]'
                            : c.severity === 'High'
                            ? 'bg-[#FAF0D8] text-[#8F6510]'
                            : c.severity === 'Medium'
                            ? 'bg-[#F4F3EE] text-[#5E5C54]'
                            : 'bg-[#EAF4EE] text-[#1E5B45]'
                        }`}
                      >
                        {c.severity}
                      </span>
                    </td>
                    <td className="py-3.5 px-3 whitespace-nowrap">
                      {c.cluster_id && c.cluster_code ? (
                        <button
                          onClick={() => onSelectCluster(c.cluster_id!)}
                          className="font-mono text-xs font-semibold text-[#1E5B45] hover:underline"
                        >
                          {c.cluster_code}
                        </button>
                      ) : (
                        <span className="text-[#8E8B82]">Unclustered</span>
                      )}
                    </td>
                    <td className="py-3.5 px-5 whitespace-nowrap text-right">
                      <button
                        type="button"
                        onClick={() => handleDeleteOne(c)}
                        disabled={deletingId === c.id}
                        className="text-[11px] font-semibold text-[#A54120] hover:underline disabled:opacity-50"
                      >
                        {deletingId === c.id ? '...' : 'Delete'}
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Log Single Complaint Modal */}
      {showNewModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <form
            onSubmit={handleSubmitSingle}
            className="bg-white border border-[#E6E4DC] rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-lg"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-lg font-semibold text-[#1C1B18]">
                Log New Banking Complaint
              </h3>
              <button
                type="button"
                onClick={() => setShowNewModal(false)}
                className="text-[#8E8B82] hover:text-[#1C1B18]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {formError && (
              <div className="p-3 rounded-lg bg-[#FBECE6] border border-[#F0C8B8] text-xs text-[#A54120]">
                {formError}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block text-[#5E5C54] font-medium mb-1">Category</label>
                <select
                  value={newForm.product_line}
                  onChange={(e) => setNewForm({ ...newForm, product_line: e.target.value })}
                  className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-2.5 py-2 text-[#1C1B18]"
                >
                  <option>Digital Banking</option>
                  <option>Checking &amp; Savings</option>
                  <option>Credit Card</option>
                  <option>Mortgage</option>
                  <option>Wire &amp; ACH Transfers</option>
                  <option>Personal Loan</option>
                </select>
              </div>
              <div>
                <label className="block text-[#5E5C54] font-medium mb-1">Channel</label>
                <select
                  value={newForm.channel}
                  onChange={(e) => setNewForm({ ...newForm, channel: e.target.value })}
                  className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-2.5 py-2 text-[#1C1B18]"
                >
                  <option>Mobile App</option>
                  <option>Call Center</option>
                  <option>Web Portal</option>
                  <option>ATM</option>
                  <option>Branch</option>
                  <option>Email</option>
                </select>
              </div>
              <div>
                <label className="block text-[#5E5C54] font-medium mb-1">Region</label>
                <select
                  value={newForm.region}
                  onChange={(e) => setNewForm({ ...newForm, region: e.target.value })}
                  className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-2.5 py-2 text-[#1C1B18]"
                >
                  <option>West</option>
                  <option>Midwest</option>
                  <option>Northeast</option>
                  <option>South</option>
                  <option>National</option>
                </select>
              </div>
              <div>
                <label className="block text-[#5E5C54] font-medium mb-1">Segment</label>
                <select
                  value={newForm.customer_segment}
                  onChange={(e) => setNewForm({ ...newForm, customer_segment: e.target.value })}
                  className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-2.5 py-2 text-[#1C1B18]"
                >
                  <option>Retail</option>
                  <option>Premier</option>
                  <option>SMB</option>
                </select>
              </div>
            </div>
            <div className="text-xs">
              <label className="block text-[#5E5C54] font-medium mb-1">Complaint Narrative</label>
              <textarea
                required
                minLength={4}
                rows={4}
                value={newForm.raw_text}
                onChange={(e) => setNewForm({ ...newForm, raw_text: e.target.value })}
                placeholder="Describe the customer complaint (e.g. ATM failed to dispense ₹5,000)..."
                className="w-full bg-[#FAF9F6] border border-[#E6E4DC] rounded-lg px-3 py-2 text-[#1C1B18]"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowNewModal(false)}
                className="px-3.5 py-2 rounded-lg bg-[#F4F3EE] text-xs text-[#1C1B18] font-medium"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-lg bg-[#1E5B45] hover:bg-[#174836] disabled:opacity-50 text-xs font-semibold text-white"
              >
                {submitting ? 'Saving...' : 'Submit Complaint'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Confirm Delete All Modal */}
      {confirmDeleteAll && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white border border-[#E6E4DC] rounded-2xl max-w-md w-full p-6 space-y-4 shadow-lg">
            <h3 className="font-serif text-lg font-semibold text-[#1C1B18]">
              Delete All Complaints?
            </h3>
            <p className="text-xs text-[#5E5C54] leading-relaxed">
              This will permanently remove all <strong>{total}</strong> complaints along with their
              discovered clusters, root-cause analyses, and corrective actions from your portal.
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmDeleteAll(false)}
                className="px-3.5 py-2 rounded-lg bg-[#F4F3EE] text-xs text-[#1C1B18] font-medium"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleDeleteAll}
                disabled={deletingAll}
                className="px-4 py-2 rounded-lg bg-[#A54120] hover:bg-[#8B3519] disabled:opacity-50 text-xs font-semibold text-white"
              >
                {deletingAll ? 'Deleting...' : 'Yes, Delete All'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
