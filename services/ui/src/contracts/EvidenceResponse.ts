/* Generated from the common JSON Schema. Run npm run contracts. */

export type CardId = string;
export type EvidenceId = string;
export type Quote = string;
export type RetrievedAt = string;
export type Source = string;
export type Url = string;
export type Items = EvidenceItem[];
export type Missing = string[];

export interface EvidenceResponse {
  items: Items;
  missing?: Missing;
}
/**
 * DATA-3. ``evidence_id`` is ``<card_id>#c<n>``.
 */
export interface EvidenceItem {
  card_id: CardId;
  evidence_id: EvidenceId;
  quote: Quote;
  retrieved_at: RetrievedAt;
  source: Source;
  url: Url;
}
