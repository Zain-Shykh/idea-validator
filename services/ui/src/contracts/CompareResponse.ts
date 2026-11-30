/* Generated from the common JSON Schema. Run npm run contracts. */

export type IdeaId = string;
export type OverallScore = number | null;
export type Confidence = number;
/**
 * The six dimensions. Declaration order is the fixed iteration order of the engine.
 */
export type Dimension = "demand_pain" | "competition" | "differentiation" | "feasibility" | "risk" | "learning";
export type EvidenceIds = string[];
export type Model = string;
export type Reason = string;
export type RubricVersion = string;
export type Score = number | null;
export type Scores = DimensionScore[];
export type Title = string;
export type Verdict = string;
export type Version = number;

export interface CompareResponse {
  a: ComparedIdea;
  b: ComparedIdea;
}
export interface ComparedIdea {
  idea_id: IdeaId;
  overall_score: OverallScore;
  scores: Scores;
  title: Title;
  verdict: Verdict;
  version: Version;
}
/**
 * DATA-4. ``score`` is null when the scorer abstains (M9-4).
 */
export interface DimensionScore {
  confidence: Confidence;
  dimension: Dimension;
  evidence_ids: EvidenceIds;
  features?: Features;
  model: Model;
  reason: Reason;
  rubric_version: RubricVersion;
  score: Score;
}
export interface Features {
  [k: string]: unknown;
}
