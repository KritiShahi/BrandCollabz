/** Data contract shared with the FastAPI backend. Field names match its JSON. */

export type Intent = "ACCEPT" | "DECLINE" | "COUNTEROFFER" | "CLARIFICATION";

export type Strategy =
  | "COMPENSATION_FOCUSED"
  | "CREATIVE_FREEDOM"
  | "LONG_TERM_PARTNERSHIP"
  | "HYBRID_COMPENSATION";

export type Objective = "awareness" | "sales" | "content";

export interface Deliverable {
  format: string;
  count: number;
}

export interface Creator {
  id: string;
  name: string;
  bio: string;
  niche: string;
  followers: number;
  engagement_rate: number;
  audience: string;
  formats: string[];
  min_rate: number;
  usual_rate: number;
  refused_categories: string[];
  available_from: string;
  /** Null when unknown. Matching then scores it as neutral. */
  average_views: number | null;
  average_likes: number | null;
  average_comments: number | null;
  response_hours: number | null;
  monthly_capacity: number | null;
  current_bookings: number | null;
  preferred_industries: string[];
  audience_interests: string[];
  /** Share of the audience by country code, from 0 to 1. */
  audience_countries: Record<string, number>;
}

export interface CampaignInput {
  brand: string;
  title: string;
  category: string;
  objective: Objective;
  budget: number;
  deliverables: Deliverable[];
  deadline: string;
  audience: string;
  allows_incentives: boolean;
}

export interface Campaign extends CampaignInput {
  id: string;
  created_at: string;
}

export interface MatchComponent {
  key: string;
  label: string;
  weight: number;
  /** Points earned, from 0 to `weight`. */
  points: number;
  note: string;
  missing: boolean;
}

export interface Match {
  creator: Creator;
  score: number;
  reason: string;
  components: MatchComponent[];
}

export interface ExcludedCreator {
  creator: Creator;
  reason: string;
}

export interface MatchResult {
  campaign: Campaign;
  matches: Match[];
  excluded: ExcludedCreator[];
}

export interface Preference {
  key: string;
  label: string;
  evidence_type: "stated" | "inferred";
  supporting_quote: string | null;
  confidence: number;
  scope: "campaign" | "general";
}

export interface Interpretation {
  intent: Intent;
  confidence: number;
  proposed_fee: number | null;
  deliverables: Deliverable[];
  objections: string[];
  questions: string[];
  future_interest: boolean;
}

export interface StrategyScore {
  strategy: Strategy;
  /** Expected reward, x·theta. */
  expected: number;
  /** Exploration bonus added by LinUCB. */
  uncertainty: number;
  feasible: boolean;
}

export interface Decision {
  strategy: Strategy;
  reason: string;
  scores: StrategyScore[];
  policy_version: string;
}

export interface ValidationCheck {
  label: string;
  passed: boolean;
  detail: string;
}

export interface Draft {
  id: string;
  audience: "creator" | "brand";
  text: string;
  /** `needed`: not written yet. `ready`: written and checked by the server. */
  state: "needed" | "ready";
  fee: number | null;
  checks: ValidationCheck[];
}

export type NegotiationStatus =
  | "needs_approval"
  | "needs_intent"
  | "waiting_creator"
  | "waiting_brand"
  | "agreed"
  | "declined";

export interface Message {
  id: string;
  sender: "manager" | "creator" | "brand";
  text: string;
  intent: Intent | null;
  created_at: string;
}

export interface Negotiation {
  id: string;
  creator: Creator;
  campaign: Campaign;
  status: NegotiationStatus;
  turn: number;
  cap: number;
  opening_fee: number | null;
  current_fee: number | null;
  ask_fee: number | null;
  messages: Message[];
  preferences: Preference[];
  interpretation: Interpretation | null;
  decision: Decision | null;
  draft: Draft | null;
  updated_at: string;
}

export interface BanditAnalytics {
  simulated: boolean;
  policy_version: string;
  feedback_count: number;
  strategies: { strategy: Strategy; selections: number; mean_reward: number }[];
  reward_over_time: { step: number; reward: number }[];
  shift: { strategy: Strategy; before: number; after: number }[];
}

export interface PolicyResult {
  policy: string;
  mean_reward: number;
  reward_std: number;
  acceptance_rate: number;
  acceptance_std: number;
  budget_compliance: number;
  routed_to_brand: number;
  mean_turns: number;
}

export interface EvaluationReport {
  simulated: boolean;
  seeds: number;
  held_out_types: string[];
  /** Results on creator types left out of training. */
  policies: PolicyResult[];
  /** Results on new deals with the creator types seen in training. Missing from older reports. */
  familiar_types?: PolicyResult[];
  notes?: { test_deals_per_seed: number };
  intents: {
    sample_size: number;
    accuracy: number;
    macro_f1: number;
    labels: Intent[];
    /** Rows are the true intent, columns the predicted one. */
    confusion: number[][];
  } | null;
}
