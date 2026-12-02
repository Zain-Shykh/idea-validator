/* Generated from the common JSON Schema. Run npm run contracts. */

export type CreatedAt = string;
export type Id = string;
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
export type NicheId = string | null;
export type Source = "own" | "generated";
export type Title = string;
export type UserId = string;
export type CreatedAt1 = string;
export type Id1 = string;
export type IdeaId1 = string;
export type Origin = "initial" | "whatif" | "challenge" | "clarify";
export type ParentVersionId = string | null;
export type Text = string;
export type Version1 = number;
export type Versions1 = IdeaVersion[];

export interface IdeaWithVerdict {
  created_at: CreatedAt;
  id: Id;
  latest_verdict?: Verdict | null;
  niche_id?: NicheId;
  source: Source;
  title: Title;
  user_id: UserId;
  versions?: Versions1;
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
export interface IdeaVersion {
  created_at: CreatedAt1;
  id: Id1;
  idea_id: IdeaId1;
  origin: Origin;
  parent_version_id?: ParentVersionId;
  text: Text;
  version: Version1;
}
