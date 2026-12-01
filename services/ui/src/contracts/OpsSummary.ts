/* Generated from the common JSON Schema. Run npm run contracts. */

export type Agent = string;
export type AvgMs = number;
export type Calls = number;
export type P50Ms = number;
export type P95Ms = number;
export type AgentLatency = AgentLatency1[];
export type BlockedInjections = number;
export type BudgetStops = number;
export type CacheHitRate = number;
export type CostPerVerdictUsd = number;
export type GeneratedAt = string;
export type RunsTotal = number;
export type ScorerFallbacks = number;
export type TotalCostUsd = number;
export type VerdictsTotal = number;

/**
 * Dashboard data (AO-6).
 */
export interface OpsSummary {
  agent_latency: AgentLatency;
  approvals: Approvals;
  blocked_injections: BlockedInjections;
  budget_stops?: BudgetStops;
  cache_hit_rate: CacheHitRate;
  cost_per_verdict_usd: CostPerVerdictUsd;
  generated_at: GeneratedAt;
  runs_by_status?: RunsByStatus;
  runs_total: RunsTotal;
  scorer_fallbacks: ScorerFallbacks;
  total_cost_usd: TotalCostUsd;
  verdict_counts: VerdictCounts;
  verdicts_total: VerdictsTotal;
}
export interface AgentLatency1 {
  agent: Agent;
  avg_ms: AvgMs;
  calls: Calls;
  p50_ms?: P50Ms;
  p95_ms: P95Ms;
}
export interface Approvals {
  [k: string]: number;
}
export interface RunsByStatus {
  [k: string]: number;
}
export interface VerdictCounts {
  [k: string]: number;
}
