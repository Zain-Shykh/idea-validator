/* Generated from the common JSON Schema. Run npm run contracts. */

export type Change = string;
/**
 * The six dimensions. Declaration order is the fixed iteration order of the engine.
 */
export type Dimension = "demand_pain" | "competition" | "differentiation" | "feasibility" | "risk" | "learning";
export type From = number | null;
export type NewScore = number;
export type VerdictLabel = "GO" | "PIVOT" | "NO-GO" | "INSUFFICIENT_EVIDENCE";
export type Stable = boolean | null;
export type To = number | null;
export type ConcreteChange = string;
export type ProposalId = string;
export type Proposals = WhatIfProposal[];

export interface WhatIfProposalsResponse {
  proposals: Proposals;
}
export interface WhatIfProposal {
  candidate: WhatWouldMakeGo;
  concrete_change: ConcreteChange;
  proposal_id: ProposalId;
}
/**
 * One change that reaches GO. ``from``/``to`` describe the score step when known.
 */
export interface WhatWouldMakeGo {
  change: Change;
  dimension?: Dimension | null;
  from?: From;
  new_score: NewScore;
  new_verdict: VerdictLabel;
  stable?: Stable;
  to?: To;
}
