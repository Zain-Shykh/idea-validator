/* Generated from the common JSON Schema. Run npm run contracts. */

export type AccessToken = string;
export type ExpiresIn = number;
export type TokenType = "bearer";

export interface TokenResponse {
  access_token: AccessToken;
  expires_in: ExpiresIn;
  token_type?: TokenType;
}
