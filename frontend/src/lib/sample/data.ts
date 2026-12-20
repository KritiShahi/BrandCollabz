/**
 * Invented creators, brands and figures for building and testing the screens.
 * Replaced by the backend's data when NEXT_PUBLIC_API_BASE_URL is set.
 */
import type { BanditAnalytics, Campaign, Creator, EvaluationReport } from "@/types";

const day = (offset: number) => new Date(Date.now() + offset * 86_400_000).toISOString().slice(0, 10);

export const creators: Creator[] = [
  {
    id: "c01", name: "Maya Rowntree", niche: "Skincare",
    bio: "Plain-spoken skincare routines for sensitive skin, filmed in one take.",
    followers: 85_000, engagement_rate: 0.065, audience: "Women 18-34, US",
    formats: ["Instagram reel", "Instagram story"], min_rate: 700, usual_rate: 900,
    refused_categories: ["Gambling"], available_from: day(2),
    average_views: 38_000, average_likes: 5_304, average_comments: 221,
    response_hours: 8, monthly_capacity: 4, current_bookings: 1,
    preferred_industries: ["Skincare", "Beauty", "Wellness"], audience_interests: ["Skincare", "Beauty", "Lifestyle"],
    audience_countries: { US: 0.64, UK: 0.12, CA: 0.08 },
  },
  {
    id: "c02", name: "Theo Kessling", niche: "Beauty",
    bio: "Barber turned grooming reviewer who tests products for a full month.",
    followers: 42_000, engagement_rate: 0.081, audience: "Men 18-34, US",
    formats: ["TikTok video", "Instagram reel"], min_rate: 400, usual_rate: 600,
    refused_categories: [], available_from: day(1),
    average_views: 24_000, average_likes: 3_232, average_comments: 170,
    response_hours: 5, monthly_capacity: 4, current_bookings: 2,
    preferred_industries: ["Beauty", "Skincare", "Fashion"], audience_interests: ["Beauty", "Fitness", "Fashion"],
    audience_countries: { US: 0.71, UK: 0.09, CA: 0.07 },
  },
  {
    id: "c03", name: "Ines Palafox", niche: "Wellness",
    bio: "Slow mornings, herbal teas and honest notes on burnout.",
    followers: 120_000, engagement_rate: 0.048, audience: "Women 25-44, US",
    formats: ["Instagram reel", "YouTube video"], min_rate: 800, usual_rate: 1_100,
    refused_categories: ["Alcohol", "Gambling"], available_from: day(4),
    average_views: 43_000, average_likes: 5_414, average_comments: 346,
    response_hours: 30, monthly_capacity: 2, current_bookings: 1,
    preferred_industries: ["Wellness", "Food", "Skincare"], audience_interests: ["Wellness", "Food", "Travel"],
    audience_countries: { US: 0.58, UK: 0.14, AU: 0.07 },
  },
  {
    id: "c04", name: "Jo Larkfield", niche: "Lifestyle",
    bio: "Small-flat living, thrift finds and weeknight dinners.",
    followers: 31_000, engagement_rate: 0.092, audience: "Women 18-34, UK",
    formats: ["Instagram reel", "TikTok video"], min_rate: 300, usual_rate: 450,
    refused_categories: [], available_from: day(0),
    average_views: 19_000, average_likes: 2_766, average_comments: 86,
    response_hours: 3, monthly_capacity: 5, current_bookings: 1,
    preferred_industries: ["Lifestyle", "Food", "Fashion"], audience_interests: ["Lifestyle", "Food", "Fashion"],
    audience_countries: { UK: 0.66, US: 0.14, IE: 0.08 },
  },
  {
    id: "c05", name: "Dev Anand-Hollis", niche: "Fitness",
    bio: "Kettlebell programmes for people who hate gyms.",
    followers: 210_000, engagement_rate: 0.037, audience: "Men 25-44, US",
    formats: ["YouTube video", "Instagram reel"], min_rate: 1_500, usual_rate: 2_200,
    refused_categories: ["Alcohol"], available_from: day(3),
    average_views: 64_000, average_likes: 7_459, average_comments: 311,
    response_hours: 48, monthly_capacity: 2, current_bookings: 1,
    preferred_industries: ["Fitness", "Wellness", "Technology"], audience_interests: ["Fitness", "Outdoors", "Wellness"],
    audience_countries: { US: 0.55, UK: 0.15, CA: 0.1 },
  },
  {
    id: "c06", name: "Priya Wexcombe", niche: "Skincare",
    bio: "Cosmetic chemist explaining what ingredients actually do.",
    followers: 64_000, engagement_rate: 0.071, audience: "Women 18-34, US",
    formats: ["TikTok video", "Instagram reel"], min_rate: 650, usual_rate: 850,
    refused_categories: [], available_from: day(40),
    average_views: 35_000, average_likes: 4_317, average_comments: 227,
    response_hours: 20, monthly_capacity: 3, current_bookings: 2,
    preferred_industries: ["Skincare", "Beauty", "Education"], audience_interests: ["Skincare", "Beauty", "Education"],
    audience_countries: { US: 0.6, CA: 0.11, UK: 0.1 },
  },
  {
    id: "c07", name: "Sol Marchetti", niche: "Food",
    bio: "Regional pasta shapes, one per week, with a lot of flour.",
    followers: 97_000, engagement_rate: 0.054, audience: "Adults 25-54, US",
    formats: ["Instagram reel", "TikTok video"], min_rate: 600, usual_rate: 800,
    refused_categories: [], available_from: day(2),
    average_views: 41_000, average_likes: 4_924, average_comments: 314,
    response_hours: 26, monthly_capacity: 3, current_bookings: 1,
    preferred_industries: ["Food", "Travel", "Lifestyle"], audience_interests: ["Food", "Travel"],
    audience_countries: { US: 0.57, CA: 0.1, UK: 0.1 },
  },
  {
    id: "c08", name: "Noor Ashgrove", niche: "Beauty",
    bio: "Makeup for glasses wearers and anyone with ten minutes.",
    followers: 56_000, engagement_rate: 0.077, audience: "Women 18-34, US",
    formats: ["Instagram reel", "Instagram story", "TikTok video"], min_rate: 500, usual_rate: 700,
    refused_categories: ["Skincare"], available_from: day(1),
    average_views: 28_000, average_likes: 4_183, average_comments: 129,
    response_hours: 10, monthly_capacity: 4, current_bookings: 2,
    preferred_industries: ["Beauty", "Fashion"], audience_interests: ["Beauty", "Fashion", "Skincare"],
    audience_countries: { US: 0.68, UK: 0.1, CA: 0.07 },
  },
  {
    id: "c09", name: "Callum Brightwater", niche: "Outdoors",
    bio: "Wild camping on a budget, whatever the forecast says.",
    followers: 73_000, engagement_rate: 0.059, audience: "Adults 18-44, UK",
    formats: ["YouTube video", "Instagram reel"], min_rate: 500, usual_rate: 750,
    refused_categories: [], available_from: day(5),
    average_views: 31_000, average_likes: 4_135, average_comments: 172,
    response_hours: 52, monthly_capacity: 2, current_bookings: 1,
    preferred_industries: ["Outdoors", "Travel"], audience_interests: ["Outdoors", "Travel", "Fitness"],
    audience_countries: { UK: 0.61, US: 0.13, IE: 0.07 },
  },
  {
    id: "c10", name: "Zadie Fenwright", niche: "Lifestyle",
    bio: "Student life, study playlists and the occasional disaster bake.",
    followers: 18_500, engagement_rate: 0.11, audience: "Women 18-24, US",
    formats: ["TikTok video", "Instagram story"], min_rate: 150, usual_rate: 250,
    refused_categories: [], available_from: day(0),
    average_views: 13_500, average_likes: 1_933, average_comments: 102,
    response_hours: 2, monthly_capacity: 5, current_bookings: 0,
    preferred_industries: ["Lifestyle", "Education", "Food"], audience_interests: ["Lifestyle", "Education", "Beauty"],
    audience_countries: { US: 0.74, CA: 0.08, UK: 0.06 },
  },
];

export const campaigns: Campaign[] = [
  {
    id: "k01", brand: "GlowUp", title: "GlowUp Launch", category: "Skincare",
    objective: "awareness", budget: 1_000,
    deliverables: [{ format: "Instagram reel", count: 2 }],
    deadline: day(24), audience: "Women 18-34, US", allows_incentives: true,
    created_at: new Date().toISOString(),
  },
  {
    id: "k02", brand: "Larder & Loaf", title: "Weeknight Pasta Kit", category: "Food",
    objective: "sales", budget: 900,
    deliverables: [{ format: "Instagram reel", count: 1 }, { format: "TikTok video", count: 1 }],
    deadline: day(18), audience: "Adults 25-54, US", allows_incentives: false,
    created_at: new Date().toISOString(),
  },
];

export const SAMPLE_OFFER = `Hi there,

I look after partnerships at GlowUp. We're launching a fragrance-free skincare serum next month and would love two Instagram reels from a creator whose audience is mostly women 18-34 in the US.

Our budget is $1,000 in total. The goal is awareness, and we're open to a small performance bonus.

Could you suggest someone?
GlowUp partnerships`;

/* The figures below exist only to lay out the charts. They are not results. */

export const bandit: BanditAnalytics = {
  simulated: true,
  policy_version: "sample",
  feedback_count: 240,
  strategies: [
    { strategy: "COMPENSATION_FOCUSED", selections: 60, mean_reward: 0.5 },
    { strategy: "CREATIVE_FREEDOM", selections: 60, mean_reward: 0.5 },
    { strategy: "LONG_TERM_PARTNERSHIP", selections: 60, mean_reward: 0.5 },
    { strategy: "HYBRID_COMPENSATION", selections: 60, mean_reward: 0.5 },
  ],
  reward_over_time: Array.from({ length: 12 }, (_, i) => ({
    step: (i + 1) * 20,
    reward: 0.5,
  })),
  shift: [
    { strategy: "COMPENSATION_FOCUSED", before: 0.5, after: 0.5 },
    { strategy: "CREATIVE_FREEDOM", before: 0.5, after: 0.5 },
    { strategy: "LONG_TERM_PARTNERSHIP", before: 0.5, after: 0.5 },
    { strategy: "HYBRID_COMPENSATION", before: 0.5, after: 0.5 },
  ],
};

const placeholder = {
  mean_reward: 0.5, reward_std: 0.05, acceptance_rate: 0.5, acceptance_std: 0.05,
  budget_compliance: 1, routed_to_brand: 0.1, mean_turns: 3,
};

export const evaluation: EvaluationReport = {
  simulated: true,
  seeds: 20,
  held_out_types: ["Premium and brand-protective", "Minimal deliverables", "Cautious questioner"],
  policies: [
    { policy: "Same strategy every time", ...placeholder },
    { policy: "Random strategy", ...placeholder },
    { policy: "LinUCB", ...placeholder },
  ],
  intents: null,
};
