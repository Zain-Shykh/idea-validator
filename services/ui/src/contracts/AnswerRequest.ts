/* Generated from the common JSON Schema. Run npm run contracts. */

/**
 * @minItems 1
 */
export type Answers = [Answer, ...Answer[]];
export type Answer1 = string;
export type QuestionId = string;

export interface AnswerRequest {
  answers: Answers;
}
export interface Answer {
  answer: Answer1;
  question_id: QuestionId;
}
