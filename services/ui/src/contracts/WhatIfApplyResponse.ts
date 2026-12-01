/* Generated from the common JSON Schema. Run npm run contracts. */

export type NewVersion = number;
export type RunId = string;

export interface WhatIfApplyResponse {
  new_version: NewVersion;
  run_id: RunId;
}
