/* Generated from the common JSON Schema. Run npm run contracts. */

export type Email = string;
export type Password = string;

export interface RegisterRequest {
  email: Email;
  password: Password;
}
