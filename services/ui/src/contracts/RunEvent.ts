/* Generated from the common JSON Schema. Run npm run contracts. */

export type Agent = string | null;
export type Data = {
  [k: string]: unknown;
} | null;
export type Message = string;
export type RunId = string;
export type Seq = number;
export type CostUsd = number;
export type Pages = number;
export type Steps = number;
export type Tokens = number;
export type Step = string | null;
export type Ts = string;
export type RunEventType =
  | "run_started"
  | "step_started"
  | "step_finished"
  | "tool_call"
  | "llm_call"
  | "cache_hit"
  | "question"
  | "approval_required"
  | "idea_dropped"
  | "verdict"
  | "run_finished"
  | "error";

export interface RunEvent {
  agent?: Agent;
  data?: Data;
  message: Message;
  run_id: RunId;
  seq: Seq;
  spend: Spend;
  step?: Step;
  ts: Ts;
  type: RunEventType;
}
export interface Spend {
  cost_usd?: CostUsd;
  pages?: Pages;
  steps?: Steps;
  tokens?: Tokens;
}
