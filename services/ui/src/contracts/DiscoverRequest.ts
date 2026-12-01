/* Generated from the common JSON Schema. Run npm run contracts. */

export type MaxIdeas = number | null;
export type NicheWish = string | null;

export interface DiscoverRequest {
  max_ideas?: MaxIdeas;
  niche_wish?: NicheWish;
}
