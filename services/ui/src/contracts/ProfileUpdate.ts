/* Generated from the common JSON Schema. Run npm run contracts. */

export type Compute = "laptop" | "free_gpu" | "paid";
export type Goal = "startup" | "portfolio" | "course_project";
export type HoursPerWeek = number;
/**
 * @maxItems 100
 */
export type Interests = string[];
/**
 * @maxItems 100
 */
export type Skills = string[];
export type TeamSize = number;
export type WeeksAvailable = number;

export interface ProfileUpdate {
  compute: Compute;
  goal: Goal;
  hours_per_week: HoursPerWeek;
  interests: Interests;
  skills: Skills;
  team_size: TeamSize;
  weeks_available: WeeksAvailable;
}
