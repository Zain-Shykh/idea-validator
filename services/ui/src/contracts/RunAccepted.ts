/* Generated from the common JSON Schema. Run npm run contracts. */

export type IdeaId = string | null;
export type RunId = string;
export type Version = number | null;

export interface RunAccepted {
  idea_id?: IdeaId;
  run_id: RunId;
  version?: Version;
}
