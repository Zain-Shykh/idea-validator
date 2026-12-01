/* Generated from the common JSON Schema. Run npm run contracts. */

export type Text = string;
export type Title = string;
export type IdeaId = string | null;

export interface ValidateRequest {
  idea: IdeaInput;
  idea_id?: IdeaId;
}
/**
 * The text of an idea, as given to agents.
 */
export interface IdeaInput {
  text: Text;
  title: Title;
}
