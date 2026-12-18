import React from 'react';
import { FileSpreadsheet, Upload } from 'lucide-react';
import type { DashboardData } from '../types';
import { CategoryProgressList, TrendLineChart } from './Charts';

interface OverviewTabProps {
  data: DashboardData | null;
  loading: boolean;
  onSelectCluster: (clusterId: number) => void;
  onNavigateModule: (tab: 'overview' | 'upload' | 'complaints' | 'clusters' | 'actions' | 'settings') => void;
}

export const OverviewTab: React.FC<OverviewTabProps> = ({
  data,
  loading,
  onSelectCluster,
  onNavigateModule,
}) => {
  if (loading && !data) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 animate-pulse">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-28 bg-white border border-[#E6E4DC] rounded-xl" />
        ))}
      </div>
    );
  }

  if (!data) return null;

  const { kpis, trend_14d, by_product, top_clusters } = data;

  if (kpis.total_complaints === 0) {
    return (
      <div className="bg-white border border-[#E6E4DC] rounded-2xl p-8 text-center max-w-2xl mx-auto mt-6 space-y-5">
        <div className="w-12 h-12 rounded-xl bg-[#EAF4EE] flex items-center justify-center mx-auto">
          <FileSpreadsheet className="w-6 h-6 text-[#165B43]" />
        </div>
        <div className="space-y-1.5">
          <h2 className="text-lg font-bold text-[#1C1B18]">
            Welcome to Your Personal Complaint Portal
          </h2>
          <p className="text-xs text-[#75726A] leading-relaxed max-w-md mx-auto">
            Your workspace is saved in MySQL and starts clean. Upload a CSV file of banking
            complaints or log individual complaints to cluster issues, identify root causes, and
            track corrective actions.
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
          <button
            onClick={() => onNavigateModule('upload')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-[#165B43] hover:bg-[#114835] text-xs font-semibold text-white"
          >
            <Upload className="w-4 h-4" /> Upload Complaints CSV
          </button>
          <button
            onClick={() => onNavigateModule('complaints')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-[#F4F3EE] hover:bg-[#EAE8E0] text-xs font-semibold text-[#1C1B18]"
          >
            Log Individual Complaint
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Top 4 Separate Editorial KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-[#E6E4DC] rounded-xl p-5 flex flex-col justify-between">
          <div className="text-xs font-medium text-[#75726A]">Total Complaints</div>
          <div className="flex items-center gap-2.5 my-2.5">
            <span className="text-3xl font-bold text-[#1C1B18] tabular-nums">
              {kpis.total_complaints}
            </span>
            <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-[#FBECE6] text-[#A54120]">
              {kpis.critical_high_complaints} High/Crit
            </span>
          </div>
          <div className="text-[11px] text-[#8E8B82]">All intake channels</div>
        </div>

        <div className="bg-white border border-[#E6E4DC] rounded-xl p-5 flex flex-col justify-between">
          <div className="text-xs font-medium text-[#75726A]">Problem Clusters</div>
          <div className="flex items-center gap-2.5 my-2.5">
            <span className="text-3xl font-bold text-[#1C1B18] tabular-nums">
              {kpis.active_clusters}
            </span>
            <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-[#FAF0D8] text-[#8F6510]">
              {kpis.surging_clusters} surging
            </span>
          </div>
          <div className="text-[11px] text-[#8E8B82]">AI-discovered themes</div>
        </div>

        <div className="bg-white border border-[#E6E4DC] rounded-xl p-5 flex flex-col justify-between">
          <div className="text-xs font-medium text-[#75726A]">Corrective Actions</div>
          <div className="flex items-center gap-2.5 my-2.5">
            <span className="text-3xl font-bold text-[#1C1B18] tabular-nums">
              {kpis.open_p0_p1_actions}
            </span>
            <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-[#EAF4EE] text-[#165B43]">
              {kpis.completed_actions} resolved
            </span>
          </div>
          <div className="text-[11px] text-[#8E8B82]">Process and system fixes</div>
        </div>

        <div className="bg-white border border-[#E6E4DC] rounded-xl p-5 flex flex-col justify-between">
          <div className="text-xs font-medium text-[#75726A]">Solved Clusters</div>
          <div className="flex flex-wrap items-center gap-2.5 my-2.5">
            <span className="text-3xl font-bold text-[#1C1B18] tabular-nums">
              {kpis.solved_clusters}
            </span>
            <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-[#EAF4EE] text-[#165B43] tabular-nums">
              {kpis.solved_complaints} complaints solved
            </span>
          </div>
          <div className="text-[11px] text-[#8E8B82] tabular-nums">
            {kpis.solved_clusters} out of {kpis.active_clusters}{' '}
            {kpis.active_clusters === 1 ? 'cluster' : 'clusters'} solved
          </div>
        </div>
      </div>

      {/* Middle 14-Day Volume Trend Card */}
      <div className="bg-white border border-[#E6E4DC] rounded-xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <h2 className="text-sm font-semibold text-[#1C1B18]">
            Complaint volume, last 14 days
          </h2>
          <div className="flex items-center gap-4 text-[11px] text-[#5E5C54]">
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#165B43]" /> Total
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#C95B34]" /> High / Critical
            </span>
          </div>
        </div>
        <TrendLineChart data={trend_14d} />
      </div>

      {/* Bottom 2-Column Section */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-7 bg-white border border-[#E6E4DC] rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-[#1C1B18]">Problem clusters</h2>
            <button
              onClick={() => onNavigateModule('clusters')}
              className="text-xs font-medium text-[#165B43] hover:underline"
            >
              View root causes →
            </button>
          </div>

          <div className="overflow-x-auto max-h-[380px] overflow-y-auto pr-1">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#ECEAE3] text-[#8E8B82]">
                  <th className="pb-2.5 font-medium">Cluster</th>
                  <th className="pb-2.5 font-medium">Product</th>
                  <th className="pb-2.5 font-medium text-right">Volume</th>
                  <th className="pb-2.5 font-medium text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F0EFE9]">
                {top_clusters.map((c) => (
                  <tr
                    key={c.id}
                    onClick={() => onSelectCluster(c.id)}
                    className="hover:bg-[#FAF9F6] cursor-pointer transition-colors"
                  >
                    <td className="py-3 pr-3 font-medium text-[#1C1B18]">
                      <span className="font-mono text-[11px] font-semibold text-[#1E5B45] mr-2">
                        {c.cluster_code}
                      </span>
                      <span>{c.title}</span>
                    </td>
                    <td className="py-3 pr-3 text-[#75726A] whitespace-nowrap">
                      {c.product_line}
                    </td>
                    <td className="py-3 pr-3 text-right font-semibold text-[#1C1B18] tabular-nums">
                      {c.complaint_count}
                    </td>
                    <td className="py-3 text-right">
                      <span
                        className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-medium ${
                          c.status === 'Solved'
                            ? 'bg-[#E6F4EC] text-[#165B3A]'
                            : c.status === 'Monitoring'
                            ? 'bg-[#FAF0D8] text-[#8F6510]'
                            : 'bg-[#F4F3EE] text-[#5E5C54]'
                        }`}
                      >
                        {c.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-5 bg-white border border-[#E6E4DC] rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-[#1C1B18]">Complaints by category</h2>
            <span className="text-[11px] text-[#8E8B82]">Share of total</span>
          </div>
          <CategoryProgressList
            items={by_product.slice(0, 5)}
            total={kpis.total_complaints}
          />
        </div>
      </div>
    </div>
  );
};
