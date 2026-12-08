/* Generated from the common JSON Schema. Run npm run contracts. */

export type MaxCostUsd = number;
export type MaxPages = number;
export type MaxSteps = number;
export type MaxTokens = number;
export type CreatedAt = string;
export type Action = string;
export type ApprovalId = string;
export type EstimatedCostUsd = number;
export type EstimatedPages = number;
export type Kind = "question" | "approval";
export type QuestionId = string;
export type Text = string;
export type Questions = ClarifyQuestion[];
export type Confidence = number;
export type Flips = string[];
export type FromCache = boolean;
export type GateResult = "pass" | "fail" | "not_checked";
export type IdeaId = string;
export type Missing = string[];
export type RunId = string;
export type Score = number | null;
export type Confidence1 = number;
/**
 * The six dimensions. Declaration order is the fixed iteration order of the engine.
 */
export type Dimension = "demand_pain" | "competition" | "differentiation" | "feasibility" | "risk" | "learning";
export type EvidenceIds = string[];
export type Model = string;
export type Reason = string;
export type RubricVersion = string;
export type Score1 = number | null;
export type Scores = DimensionScore[];
export type Flipped = number;
export type Runs = number;
export type Stability = "STABLE" | "BORDERLINE";
export type TGo = number;
export type TNo = number;
export type Floor = number;
export type VerdictLabel = "GO" | "PIVOT" | "NO-GO" | "INSUFFICIENT_EVIDENCE";
export type Version = number;
export type Engine = string;
export type KbVersion = string | null;
export type ProfileWeights = string;
export type Rubrics = string;
export type Competition = number;
export type DemandPain = number;
export type Differentiation = number;
export type Feasibility = number;
export type Learning = number;
export type Risk = number;
export type Change = string;
export type From = number | null;
export type NewScore = number;
export type Stable = boolean | null;
export type To = number | null;
export type WhatWouldMakeGo = WhatWouldMakeGo1[];
export type Verdicts = Verdict[];
export type RunId1 = string;
export type CostUsd = number;
export type Pages = number;
export type Steps = number;
export type Tokens = number;
/**
 * Run lifecycle (architecture §6.1).
 */
export type RunState =
  | "QUEUED"
  | "RUNNING"
  | "AWAITING_INPUT"
  | "AWAITING_APPROVAL"
  | "COMPLETED"
  | "FAILED"
  | "BUDGET_STOPPED"
  | "CANCELLED";
export type UpdatedAt = string;
export type Workflow = "discover" | "validate";

export interface RunStatus {
  budget: Budget;
  created_at: CreatedAt;
  pending?: PendingInput | null;
  result?: RunResult | null;
  run_id: RunId1;
  spend: Spend;
  status: RunState;
  updated_at: UpdatedAt;
  workflow: Workflow;
}
export interface Budget {
  max_cost_usd: MaxCostUsd;
  max_pages: MaxPages;
  max_steps: MaxSteps;
  max_tokens: MaxTokens;
}
export interface PendingInput {
  approval?: ApprovalRequest | null;
  kind: Kind;
  questions?: Questions;
}
/**
 * What the student is asked to approve, with its stated cost (U4).
 */
export interface ApprovalRequest {
  action: Action;
  approval_id: ApprovalId;
  estimated_cost_usd: EstimatedCostUsd;
  estimated_pages: EstimatedPages;
}
export interface ClarifyQuestion {
  question_id: QuestionId;
  text: Text;
}
/**
 * Verdict cards, ranked for Discover (one entry for Validate).
 */
export interface RunResult {
  gaps?: Gaps;
  reasons?: Reasons;
  verdicts: Verdicts;
}
/**
 * idea_id -> complaints and missing features (Discover)
 */
export interface Gaps {
  [k: string]: string[];
}
/**
 * idea_id -> one-line reason
 */
export interface Reasons {
  [k: string]: string;
}
/**
 * DATA-5 plus ``missing``, ``gate_details``, ``flips``, ``from_cache``. Only M11 builds it.
 */
export interface Verdict {
  confidence: Confidence;
  flips?: Flips;
  from_cache?: FromCache;
  gate_details?: GateDetails;
  gates: Gates;
  idea_id: IdeaId;
  missing?: Missing;
  run_id: RunId;
  score: Score;
  scores: Scores;
  sensitivity: Sensitivity;
  stability: Stability;
  thresholds: Thresholds;
  verdict: VerdictLabel;
  version: Version;
  versions: Versions;
  weakest_dimension: Dimension | null;
  weights: Weights;
  what_would_make_go: WhatWouldMakeGo;
}
export interface GateDetails {
  [k: string]: string;
}
export interface Gates {
  duplicate: GateResult;
  evidence: GateResult;
  feasibility: GateResult;
  risk: GateResult;
}
/**
 * DATA-4. ``score`` is null when the scorer abstains (M9-4).
 */
export interface DimensionScore {
  confidence: Confidence1;
  dimension: Dimension;
  evidence_ids: EvidenceIds;
  features?: Features;
  model: Model;
  reason: Reason;
  rubric_version: RubricVersion;
  score: Score1;
}
export interface Features {
  [k: string]: unknown;
}
export interface Sensitivity {
  flipped: Flipped;
  runs: Runs;
}
export interface Thresholds {
  T_go: TGo;
  T_no: TNo;
  floor: Floor;
}
/**
 * Versions recorded on every verdict (AO-3, architecture §8.5).
 */
export interface Versions {
  engine: Engine;
  kb_version?: KbVersion;
  profile_weights: ProfileWeights;
  prompts?: Prompts;
  rubrics: Rubrics;
}
export interface Prompts {
  [k: string]: string;
}
export interface Weights {
  competition: Competition;
  demand_pain: DemandPain;
  differentiation: Differentiation;
  feasibility: Feasibility;
  learning: Learning;
  risk: Risk;
}
/**
 * One change that reaches GO. ``from``/``to`` describe the score step when known.
 */
export interface WhatWouldMakeGo1 {
  change: Change;
  dimension?: Dimension | null;
  from?: From;
  new_score: NewScore;
  new_verdict: VerdictLabel;
  stable?: Stable;
  to?: To;
}
export interface Spend {
  cost_usd?: CostUsd;
  pages?: Pages;
  steps?: Steps;
  tokens?: Tokens;
}
