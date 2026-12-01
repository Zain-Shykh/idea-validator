/* Generated from the common JSON Schema. Run npm run contracts. */

export type Compute = "laptop" | "free_gpu" | "paid";
export type Goal = "startup" | "portfolio" | "course_project";
export type HoursPerWeek = number;
export type Interests = string[];
export type Skills = string[];
export type TeamSize = number;
export type UserId = string;
export type Version = number;
export type WeeksAvailable = number;

/**
 * DATA-2. ``version`` increases on every profile change and is part of cache keys.
 */
export interface StudentProfile {
  compute: Compute;
  goal: Goal;
  hours_per_week: HoursPerWeek;
  interests: Interests;
  skills: Skills;
  team_size: TeamSize;
  user_id: UserId;
  version?: Version;
  weeks_available: WeeksAvailable;
}
