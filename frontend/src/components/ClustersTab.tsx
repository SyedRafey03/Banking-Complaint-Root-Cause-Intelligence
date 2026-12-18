import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import type {
  Cluster,
  ClusterStatus,
  Complaint,
  CorrectiveAction,
  RootCauseAnalysis,
} from '../types';

interface ClustersTabProps {
  clusters: Cluster[];
  selectedClusterId: number | null;
  onSelectCluster: (id: number) => void;
  onRefreshAll: () => void;
}

export const ClustersTab: React.FC<ClustersTabProps> = ({
  clusters,
  selectedClusterId,
  onSelectCluster,
  onRefreshAll,
}) => {
  const [detail, setDetail] = useState<{
    cluster: Cluster;
    root_cause: RootCauseAnalysis | null;
    actions: CorrectiveAction[];
    complaints: Complaint[];
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [statusSaved, setStatusSaved] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);

  const activeId = selectedClusterId ?? clusters[0]?.id ?? null;

  const loadDetail = async (id: number) => {
    setLoading(true);
    setStatusSaved(false);
    setStatusError(null);
    try {
      const res = await api.getClusterDetail(id);
      setDetail(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeId !== null) {
      loadDetail(activeId);
    } else {
      setDetail(null);
    }
  }, [activeId]);

  // Pick 3 concise key causal points (Direct Cause, Technical/Gap, Core Root Cause)
  const keyReasons = detail?.root_cause?.five_whys
    ? [
        detail.root_cause.five_whys[1],
        detail.root_cause.five_whys[2],
        detail.root_cause.five_whys[detail.root_cause.five_whys.length - 1],
      ].filter(Boolean)
    : [];

  const handleClusterStatus = async (status: ClusterStatus) => {
    if (!activeId) return;
    setStatusError(null);
    setStatusSaved(false);
    if (detail) {
      setDetail({
        ...detail,
        cluster: {
          ...detail.cluster,
          status,
          solved_reason_index: null,
        },
      });
    }
    try {
      await api.updateClusterStatus(activeId, status, null);
      await loadDetail(activeId);
      setStatusSaved(true);
      await onRefreshAll();
    } catch (e) {
      setStatusError(
        e instanceof Error ? e.message : 'Unable to save status. Please restart the server.'
      );
      await loadDetail(activeId);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
      {/* Left Cluster List */}
      <div className="lg:col-span-4 space-y-2.5 max-h-[78vh] overflow-y-auto pr-1">
        {clusters.map((c) => {
          const selected = c.id === activeId;
          return (
            <button
              key={c.id}
              onClick={() => onSelectCluster(c.id)}
              className={`w-full text-left p-4 rounded-xl border transition-all ${
                selected
                  ? 'bg-white border-[#1E5B45] ring-1 ring-[#1E5B45]'
                  : 'bg-white border-[#E6E4DC] hover:border-[#C8C4B8]'
              }`}
            >
              <div className="flex items-center justify-between gap-2 mb-1">
                <div className="flex items-center gap-1.5">
                  <span className="font-mono text-[11px] font-semibold text-[#1E5B45]">
                    {c.cluster_code}
                  </span>
                  {c.status !== 'Active' && (
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-medium ${
                        c.status === 'Solved'
                          ? 'bg-[#E6F4EC] text-[#165B3A]'
                          : 'bg-[#FAF0D8] text-[#8F6510]'
                      }`}
                    >
                      {c.status}
                    </span>
                  )}
                </div>
                <span className="text-[11px] text-[#75726A] tabular-nums">
                  {c.complaint_count} complaints
                </span>
              </div>
              <div className="text-[13px] font-semibold text-[#1C1B18] leading-snug mb-2">
                {c.title}
              </div>
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-[#75726A]">{c.product_line}</span>
                <span
                  className={`font-semibold tabular-nums ${
                    c.velocity_7d_pct >= 25 ? 'text-[#A54120]' : 'text-[#75726A]'
                  }`}
                >
                  {c.velocity_7d_pct > 0 ? `+${c.velocity_7d_pct}%` : `${c.velocity_7d_pct}%`} · 7d
                </span>
              </div>
            </button>
          );
        })}
      </div>

      {/* Right Focused Root-Cause Explanation */}
      <div className="lg:col-span-8">
        {loading && !detail ? (
          <div className="h-80 bg-white border border-[#E6E4DC] rounded-xl animate-pulse" />
        ) : detail ? (
          <div className="bg-white border border-[#E6E4DC] rounded-xl p-6 space-y-5">
            {/* Concise Header */}
            {statusError && (
              <div className="p-3 rounded-lg bg-[#FBECE6] border border-[#F0C8B8] text-xs text-[#A54120]">
                {statusError}
              </div>
            )}
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#ECEAE3] pb-4">
              <div className="space-y-1 max-w-xl">
                <div className="flex items-center gap-2 text-xs text-[#75726A]">
                  <span className="font-mono font-semibold text-[#1E5B45]">
                    {detail.cluster.cluster_code}
                  </span>
                  <span>
                    {detail.cluster.product_line} · {detail.cluster.complaint_count} complaints
                  </span>
                </div>
                <h2 className="font-serif text-xl sm:text-2xl font-semibold text-[#1C1B18] leading-snug">
                  {detail.cluster.title}
                </h2>
              </div>

              <div className="flex items-center gap-2">
                {statusSaved && (
                  <span className="text-[11px] font-medium text-[#1E5B45] bg-[#EAF4EE] px-2.5 py-1 rounded-full">
                    Saved
                  </span>
                )}
                <select
                  value={detail.cluster.status}
                  onChange={(e) => handleClusterStatus(e.target.value as ClusterStatus)}
                  className={`text-xs border rounded-lg px-3 py-1.5 font-medium transition-colors focus:outline-none ${
                    detail.cluster.status === 'Solved'
                      ? 'bg-[#E6F4EC] border-[#7EC29A] text-[#165B3A]'
                      : detail.cluster.status === 'Monitoring'
                      ? 'bg-[#FAF0D8] border-[#E8C574] text-[#8F6510]'
                      : 'bg-white border-[#E6E4DC] text-[#1C1B18]'
                  }`}
                >
                  <option value="Active">Active</option>
                  <option value="Monitoring">Monitoring</option>
                  <option value="Solved">Solved</option>
                </select>
              </div>
            </div>

            {/* Root Cause Explanation (Clear & Focused) */}
            {detail.root_cause ? (
              <div className="space-y-4">
                <div className="bg-[#F2F7F4] border border-[#D4E6DC] rounded-xl p-5 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <span className="font-semibold text-[#1E5B45] uppercase tracking-wider">
                      Root Cause · {detail.root_cause.operational_category}
                    </span>
                    <span className="font-medium text-[#1E5B45] bg-white border border-[#D4E6DC] px-2.5 py-0.5 rounded-full">
                      {Math.round(detail.root_cause.confidence_score * 100)}% confidence
                    </span>
                  </div>

                  <h3 className="text-base font-bold text-[#1C1B18]">
                    {detail.root_cause.hypothesis_title}
                  </h3>

                  <p className="text-xs sm:text-[13px] text-[#3E3C36] leading-relaxed">
                    {detail.root_cause.executive_summary}
                  </p>
                </div>

                {/* Why It Happens (3 Clear Bullet Points) */}
                {keyReasons.length > 0 && (
                  <div className="space-y-2 pt-1">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8E8B82]">
                      Why This Problem Is Occurring
                    </div>
                    <ul className="space-y-2 text-xs text-[#3E3C36]">
                      {keyReasons.map((item, idx) => (
                        <li
                          key={idx}
                          className="flex items-start gap-2.5 bg-[#FAF9F6] border border-[#ECEAE3] rounded-lg px-3.5 py-2.5"
                        >
                          <span className="w-5 h-5 rounded-full bg-[#1E5B45] text-white text-[10px] font-bold flex items-center justify-center shrink-0 mt-0.5">
                            {idx + 1}
                          </span>
                          <span className="leading-relaxed">{item.finding}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Compact Recommended Fixes */}
                {detail.actions.length > 0 && (
                  <div className="space-y-2 pt-1">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8E8B82]">
                      Recommended Fixes
                    </div>
                    <div className="space-y-1.5">
                      {detail.actions.map((act) => (
                        <div
                          key={act.id}
                          className="flex flex-wrap items-center justify-between gap-2 border border-[#E6E4DC] rounded-lg px-3.5 py-2.5 text-xs"
                        >
                          <span className="font-medium text-[#1C1B18]">{act.title}</span>
                          <div className="flex items-center gap-2">
                            <span
                              className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                                act.priority.startsWith('P0')
                                  ? 'bg-[#FBECE6] text-[#A54120]'
                                  : 'bg-[#FAF0D8] text-[#8F6510]'
                              }`}
                            >
                              {act.priority.replace('-', ' · ')}
                            </span>
                            <span className="text-[11px] text-[#75726A]">{act.owner_department}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="text-xs text-[#75726A]">
                No root-cause analysis yet. Upload a CSV to generate it.
              </div>
            )}
          </div>
        ) : (
          <div className="h-64 bg-white border border-[#E6E4DC] rounded-xl flex items-center justify-center text-sm text-[#8E8B82]">
            No clusters yet. Upload a CSV or analyze your complaints to view root causes.
          </div>
        )}
      </div>
    </div>
  );
};
