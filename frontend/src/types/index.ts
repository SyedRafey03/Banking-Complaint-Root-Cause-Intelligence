export type SeverityLevel = 'Low' | 'Medium' | 'High' | 'Critical';
export type ActionStatus = 'Proposed' | 'Solved' | 'In Progress' | 'Implemented' | 'Verified';
export type ClusterStatus = 'Active' | 'Monitoring' | 'Solved';
export type ThemeMode = 'light' | 'dark';

export interface Complaint {
  id: number;
  external_ref: string;
  received_at: string;
  channel: string;
  product_line: string;
  region: string;
  customer_segment: string;
  severity: SeverityLevel;
  regulatory_flag: string;
  raw_text: string;
  extracted_entities: {
    error_codes?: string[];
    amounts?: string[];
    systems?: string[];
    regulatory_signals?: string[];
  };
  sentiment_score: number;
  urgency_score: number;
  status: string;
  cluster_id: number | NoneOrNumber;
  cluster_code?: string | null;
  cluster_title?: string | null;
  created_at: string;
}

type NoneOrNumber = number | null;

export interface TimelinePoint {
  date: string;
  count: number;
}

export interface Cluster {
  id: number;
  cluster_code: string;
  title: string;
  summary: string;
  product_line: string;
  primary_channel: string;
  primary_region: string;
  complaint_count: number;
  recent_7d_count: number;
  baseline_7d_avg: number;
  velocity_7d_pct: number;
  cohesion_score: number;
  severity_score: number;
  avg_sentiment: number;
  regulatory_count: number;
  top_keywords: string[];
  channel_breakdown: Record<string, number>;
  timeline: TimelinePoint[];
  status: ClusterStatus;
  solved_reason_index?: number | null;
  has_root_cause: boolean;
  root_cause_category: string | null;
  open_actions_count: number;
  created_at: string;
  updated_at: string;
}

export interface FiveWhyItem {
  level: string;
  finding: string;
}

export interface EvidenceQuote {
  complaint_id: number;
  external_ref: string;
  received_at: string;
  channel: string;
  region: string;
  severity: SeverityLevel;
  regulatory_flag: string;
  excerpt: string;
}

export interface AgentTraceStep {
  step: number;
  agent: string;
  status: string;
  duration_ms: number;
  output_summary: string;
}

export interface RootCauseAnalysis {
  id: number;
  cluster_id: number;
  hypothesis_title: string;
  operational_category: string;
  executive_summary: string;
  confidence_score: number;
  timeline_correlation: string;
  affected_systems: string[];
  five_whys: FiveWhyItem[];
  ishikawa_factors: Record<string, string[]>;
  evidence_quotes: EvidenceQuote[];
  regulatory_assessment: {
    risk_level: string;
    flagged_complaints: number;
    regulations: Record<string, number>;
    obligations: string[];
  };
  agent_trace: AgentTraceStep[];
  investigator_mode: string;
  created_at: string;
}

export interface CorrectiveAction {
  id: number;
  action_code: string;
  cluster_id: number;
  cluster_code?: string | null;
  cluster_title?: string | null;
  root_cause_id: number | null;
  title: string;
  description: string;
  action_type: string;
  owner_department: string;
  priority: 'P0-Immediate' | 'P1-High' | 'P2-Medium' | 'P3-Low';
  target_due_date: string;
  estimated_reduction_pct: number;
  kpi_metric: string;
  status: ActionStatus;
  impact_notes: string;
  created_at: string;
  updated_at: string;
}

export interface PipelineRun {
  id: number;
  run_type: string;
  complaints_processed: number;
  clusters_discovered: number;
  silhouette_score: number;
  root_causes_generated: number;
  actions_recommended: number;
  duration_ms: number;
  mode: string;
  notes: string;
  created_at: string;
}

export interface DashboardData {
  kpis: {
    total_complaints: number;
    clustered_complaints: number;
    clustering_coverage_pct: number;
    critical_high_complaints: number;
    regulatory_flagged_complaints: number;
    active_clusters: number;
    surging_clusters: number;
    solved_clusters: number;
    solved_complaints: number;
    open_p0_p1_actions: number;
    total_actions: number;
    completed_actions: number;
  };
  trend_14d: { date: string; total: number; high_critical: number }[];
  by_product: { name: string; count: number }[];
  by_channel: { name: string; count: number }[];
  by_regulation: { name: string; count: number }[];
  top_clusters: Cluster[];
  latest_pipeline_run: PipelineRun | null;
}

export interface AuthUser {
  id: number;
  employee_id: string | null;
  full_name: string;
  email: string;
  role: string;
  avatar_data?: string | null;
  theme_mode?: ThemeMode;
  created_at: string;
}

export interface CsvUploadResult {
  filename: string;
  mode: string;
  ingestion: {
    inserted_count: number;
    assigned_to_existing_clusters: number;
  };
  pipeline: {
    complaints_processed: number;
    clusters_discovered: number;
    silhouette_score: number;
    root_causes_generated: number;
    actions_recommended: number;
    duration_ms: number;
    mode: string;
  } | null;
  discovered_clusters: {
    id: number;
    cluster_code: string;
    title: string;
    product_line: string;
    complaint_count: number;
    severity_score: number;
    hypothesis_title: string | null;
    operational_category: string | null;
    actions_count: number;
  }[];
}
