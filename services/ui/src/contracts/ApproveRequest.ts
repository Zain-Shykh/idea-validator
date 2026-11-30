/* Generated from the common JSON Schema. Run npm run contracts. */

export type ApprovalId = string;
export type Decision = "approve" | "decline";

export interface ApproveRequest {
  approval_id: ApprovalId;
  decision: Decision;
}
