/**
 * A stand-in for the FastAPI backend, so every screen can be built and tested
 * before it exists. Replies are read with keyword rules and strategies are
 * picked by simple conditions: there is no LLM and no LinUCB here, so it never
 * returns strategy scores.
 */
import type { Api } from "@/lib/api";
import { firstName, isClosed, listDeliverables, longDate, money } from "@/lib/format";
import type {
  Campaign, CampaignInput, Creator, Decision, Draft, Intent, Interpretation, Match,
  MatchComponent, MatchResult, Message, Negotiation, Preference, Strategy,
} from "@/types";
import { bandit, campaigns as seedCampaigns, creators, evaluation } from "./data";

interface Store {
  campaigns: Campaign[];
  negotiations: Negotiation[];
  requests: string[];
}

const KEY = "creatordeal-sample-v1";
const FEE_STEP = 50;

const pause = (ms = 250) => new Promise((resolve) => setTimeout(resolve, ms));
const uid = (prefix: string) => `${prefix}${crypto.randomUUID().slice(0, 8)}`;
const hoursAgo = (h: number) => new Date(Date.now() - h * 3_600_000).toISOString();

/* ---------- storage ---------- */

function load(): Store {
  const saved = window.localStorage.getItem(KEY);
  if (saved) {
    try {
      return JSON.parse(saved) as Store;
    } catch {
      window.localStorage.removeItem(KEY);
    }
  }
  const store = seed();
  save(store);
  return store;
}

const save = (store: Store) => window.localStorage.setItem(KEY, JSON.stringify(store));

export function resetSampleData() {
  window.localStorage.removeItem(KEY);
}

function find(store: Store, id: string): Negotiation {
  const negotiation = store.negotiations.find((n) => n.id === id);
  if (!negotiation) throw new Error("This deal doesn't exist. Go back to Today to see current deals.");
  return negotiation;
}

async function change(id: string, apply: (n: Negotiation, store: Store) => void) {
  await pause();
  const store = load();
  const negotiation = find(store, id);
  apply(negotiation, store);
  negotiation.updated_at = new Date().toISOString();
  save(store);
  return structuredClone(negotiation);
}

/* ---------- matching ---------- */

const RELATED: Record<string, string[]> = {
  Skincare: ["Beauty", "Wellness", "Lifestyle"],
  Beauty: ["Skincare", "Fashion", "Lifestyle"],
  Fashion: ["Beauty", "Lifestyle"],
  Wellness: ["Skincare", "Fitness", "Lifestyle"],
  Food: ["Lifestyle", "Wellness", "Travel"],
  Fitness: ["Wellness", "Outdoors"],
  Outdoors: ["Fitness", "Travel", "Lifestyle"],
  Travel: ["Outdoors", "Food", "Lifestyle"],
  Lifestyle: ["Beauty", "Fashion", "Food", "Wellness", "Travel", "Parenting", "Entertainment"],
  Parenting: ["Lifestyle", "Education"],
  Technology: ["Gaming", "Education", "Finance"],
  Gaming: ["Technology", "Entertainment"],
  Finance: ["Education", "Technology"],
  Education: ["Finance", "Technology", "Parenting"],
  Entertainment: ["Gaming", "Lifestyle"],
  Alcohol: ["Food", "Lifestyle", "Entertainment"],
};

function match(campaign: Campaign): MatchResult {
  const matches: Match[] = [];
  const excluded: MatchResult["excluded"] = [];

  for (const creator of creators) {
    if (creator.min_rate > campaign.budget) {
      excluded.push({ creator, reason: `Minimum rate is ${money(creator.min_rate)}, above the ${money(campaign.budget)} budget` });
    } else if (creator.refused_categories.includes(campaign.category)) {
      excluded.push({ creator, reason: `Doesn't take ${campaign.category.toLowerCase()} campaigns` });
    } else if (campaign.category === "Alcohol" && /\b(1\d|20)-(1\d|2[0-4])\b/.test(creator.audience)) {
      excluded.push({ creator, reason: "Audience is too young for an alcohol campaign" });
    } else if (creator.monthly_capacity != null && (creator.current_bookings ?? 0) >= creator.monthly_capacity) {
      excluded.push({ creator, reason: `Fully booked, with ${creator.current_bookings} of ${creator.monthly_capacity} brand deals taken this month` });
    } else if (campaign.deadline && creator.available_from > campaign.deadline) {
      excluded.push({ creator, reason: "Not available before the deadline" });
    } else {
      matches.push(score(creator, campaign));
    }
  }
  matches.sort((a, b) => b.score - a.score);
  return { campaign, matches, excluded };
}

/** A simpler version of the scoring in backend/app/services/matching.py, with the same weights. */
function score(creator: Creator, campaign: Campaign): Match {
  const same = creator.niche === campaign.category;
  const related = RELATED[campaign.category]?.includes(creator.niche);
  const audienceKnown = campaign.audience.trim().length > 0;
  const audienceWords = campaign.audience.toLowerCase().split(/[\s,]+/).filter(Boolean);
  const overlap = audienceWords.filter((w) => creator.audience.toLowerCase().includes(w)).length;
  const audience = audienceKnown ? overlap / audienceWords.length : 0.5;
  const fits = campaign.deliverables.filter((d) => creator.formats.includes(d.format)).length;
  const format = campaign.deliverables.length ? fits / campaign.deliverables.length : 0.5;
  const pay = Math.min(1, campaign.budget / creator.usual_rate);
  const engagement = Math.min(1, creator.engagement_rate / 0.1);
  const wants = creator.preferred_industries.includes(campaign.category);
  const niche = 0.8 * (same ? 1 : related ? 0.6 : 0.1) + (wants ? 0.2 : 0);
  const interested = creator.audience_interests.includes(campaign.category) ? 1 : 0;
  const unit = (value: number) => Math.min(1, Math.max(0, value));
  const cost = creator.average_views ? (1000 * creator.usual_rate) / creator.average_views : null;
  const hours = creator.response_hours;
  const daysLeft = (new Date(campaign.deadline).getTime() - Date.now()) / 86_400_000;
  const slowest = daysLeft <= 14 ? 48 : 96;

  const part = (
    key: string, label: string, weight: number, value: number, note: string, missing = false,
  ): MatchComponent => ({ key, label, weight, points: Math.round(weight * value), note, missing });

  const components = [
    part("niche", "Niche and product", 20, niche,
      (same ? `Covers ${creator.niche.toLowerCase()} directly` : related ? `${creator.niche} sits close to ${campaign.category.toLowerCase()}` : `${creator.niche} is far from ${campaign.category.toLowerCase()}`)
        + (wants ? `, and wants ${campaign.category.toLowerCase()} brands` : "")),
    part("audience", "Audience and goal", 20, 0.85 * audience + 0.15 * interested,
      audienceKnown ? creator.audience : "The offer doesn't say who it's for", !audienceKnown),
    part("pay", "Pay", 15, pay, `Usually charges ${money(creator.usual_rate)}`),
    part("format", "Content format", 10, format, format === 1 ? "Makes every format requested" : "Doesn't make every format requested"),
    part("engagement", "Engagement", 10, engagement, `${(creator.engagement_rate * 100).toFixed(1)}% engagement`),
    part("value", "Value for money", 10, cost === null ? 0.5 : unit((45 - cost) / 30),
      cost === null ? "Views per post aren't known" : `About ${money(cost)} per 1,000 views at their usual rate`, cost === null),
    part("preferences", "Stated preferences", 10, 0.5, "No preferences on record yet", true),
    part("response", "Reply speed", 5, hours === null ? 0.5 : unit((slowest - hours) / (slowest - 12)),
      hours === null ? "Reply time isn't known" : `Usually replies within ${hours} hours`, hours === null),
  ];
  const best = [...components].filter((c) => !c.missing).sort((a, b) => b.points / b.weight - a.points / a.weight);
  return {
    creator,
    score: components.reduce((sum, c) => sum + c.points, 0),
    components,
    reason: `${best[0].note}. ${best[1].note}.`,
  };
}

/* ---------- reading replies ---------- */

const PREFERENCE_RULES: { key: string; label: string; pattern: RegExp }[] = [
  { key: "creative_control", label: "Creative control", pattern: /[^.!?]*\b(creative (control|freedom)|my own (way|style))\b[^.!?]*/i },
  { key: "fixed_pay", label: "Guaranteed pay", pattern: /[^.!?]*\b(guaranteed|flat fee|fixed (fee|pay))\b[^.!?]*/i },
  { key: "long_term", label: "Ongoing work", pattern: /[^.!?]*\b(long[- ]term|ongoing|future (launches|campaigns|work))\b[^.!?]*/i },
];

export function readReply(text: string): { reading: Interpretation; preferences: Preference[] } {
  const figures = [...text.matchAll(/\$\s?([\d,]+)/g)].map((m) => Number(m[1].replace(/,/g, "")));
  const says = (pattern: RegExp) => pattern.test(text);
  const fee = figures.length ? Math.max(...figures) : null;
  const conditional = says(/\b(but|if|unless|only)\b/i);

  let intent: Intent = "CLARIFICATION";
  let confidence = 0.4;
  if (says(/\b(not (a fit|interested|for me)|no thanks|have to pass|i'?ll pass|decline)\b/i)) {
    [intent, confidence] = ["DECLINE", 0.9];
  } else if (fee !== null || says(/\b(below my|usual rate|instead|could (you|we) do)\b/i)) {
    [intent, confidence] = ["COUNTEROFFER", fee === null ? 0.6 : 0.95];
  } else if (says(/\b(sounds (good|great|reasonable)|happy to|deal|i'?m in|let'?s do it|accept)\b/i) && !conditional) {
    [intent, confidence] = ["ACCEPT", 0.9];
  } else if (text.includes("?")) {
    [intent, confidence] = ["CLARIFICATION", 0.9];
  }

  const objections: string[] = [];
  if (says(/\b(below|low|rate|budget)\b/i)) objections.push("Pay");
  if (says(/\b(deadline|too soon|timeline|busy)\b/i)) objections.push("Timeline");
  if (says(/\b(too many|fewer)\b/i)) objections.push("Deliverables");

  const preferences = PREFERENCE_RULES.flatMap(({ key, label, pattern }): Preference[] => {
    const quote = text.match(pattern)?.[0].trim();
    return quote
      ? [{ key, label, evidence_type: "stated", supporting_quote: quote, confidence: 1, scope: "general" }]
      : [];
  });

  return {
    reading: {
      intent, confidence, proposed_fee: intent === "COUNTEROFFER" ? fee : null, deliverables: [],
      objections, questions: text.match(/[^.!?]+\?/g)?.map((q) => q.trim()) ?? [],
      future_interest: preferences.some((p) => p.key === "long_term"),
    },
    preferences,
  };
}

/* ---------- next step ---------- */

function chooseStrategy(n: Negotiation): Decision {
  const has = (key: string) => n.preferences.some((p) => p.key === key);
  const name = firstName(n.creator.name);
  let strategy: Strategy = n.campaign.allows_incentives ? "HYBRID_COMPENSATION" : "COMPENSATION_FOCUSED";
  let reason = "A safe opening while we know little about this creator.";
  if (has("creative_control")) {
    strategy = "CREATIVE_FREEDOM";
    reason = `${name} asked to keep creative control.`;
  } else if (n.interpretation?.objections.includes("Pay") || has("fixed_pay")) {
    strategy = "COMPENSATION_FOCUSED";
    reason = `${name}'s main concern is pay.`;
  } else if (has("long_term")) {
    strategy = "LONG_TERM_PARTNERSHIP";
    reason = `${name} is interested in ongoing work.`;
  }
  return { strategy, reason, scores: [], policy_version: "sample" };
}

const draftFor = (audience: Draft["audience"], fee: number | null): Draft => ({
  id: uid("d"), audience, fee, text: "", state: "needed", checks: [],
});

/** Moves 7/8 of the way to the creator's ask, and never past the cap. */
function nextFee(n: Negotiation): number {
  const current = n.current_fee ?? 0;
  const ask = n.ask_fee ?? current;
  if (ask <= current) return current;
  const step = Math.round((current + (ask - current) * 0.875) / FEE_STEP) * FEE_STEP;
  return Math.min(n.cap, ask, Math.max(current, step));
}

function advance(n: Negotiation) {
  const reading = n.interpretation;
  if (!reading) return;
  n.status = "needs_approval";
  if (reading.intent === "ACCEPT" || reading.intent === "DECLINE") {
    n.draft = draftFor("creator", reading.intent === "ACCEPT" ? n.current_fee : null);
    return;
  }
  if (reading.intent === "CLARIFICATION") {
    n.draft = draftFor("creator", n.current_fee);
    return;
  }
  n.decision = chooseStrategy(n);
  n.draft = n.ask_fee !== null && n.ask_fee > n.cap
    ? draftFor("brand", n.ask_fee)
    : draftFor("creator", nextFee(n));
}

function writeDraft(n: Negotiation): string {
  const name = firstName(n.creator.name);
  const work = listDeliverables(n.campaign.deliverables);
  const fee = n.draft?.fee;
  const control = n.preferences.some((p) => p.key === "creative_control");
  if (n.draft?.audience === "brand") {
    return `Hi ${n.campaign.brand} team,\n\n${n.creator.name} is interested in ${n.campaign.title} but has asked for ${money(n.ask_fee ?? 0)} for ${work}. That is above the ${money(n.cap)} you approved.\n\nWould you like to raise the budget for this creator, or should we look at someone else?`;
  }
  switch (n.interpretation?.intent) {
    case "ACCEPT":
      return `Hi ${name},\n\nThat's great news. To confirm what we've agreed in principle: ${work} for ${money(fee ?? 0)}, due ${longDate(n.campaign.deadline)}.${n.interpretation.future_interest ? " I've also noted your interest in future work and will pass it on." : ""}\n\nI'll share the next steps once the brand has signed off.`;
    case "DECLINE":
      return `Hi ${name},\n\nThanks for letting me know. I'll close this one, and I appreciate you taking the time to look at it.`;
    case "CLARIFICATION":
      return `Hi ${name},\n\nGood question. Here is what the brief says: ${work} for ${n.campaign.brand}, aimed at ${n.campaign.audience || "a general audience"}, due ${longDate(n.campaign.deadline)}. If that doesn't cover it, I'll check with the brand and come back to you.`;
    default:
      return n.turn === 0
        ? `Hi ${name},\n\n${n.campaign.brand} is planning ${n.campaign.title} and your work on ${n.creator.niche.toLowerCase()} is a strong fit. They'd like ${work} for ${money(fee ?? 0)}, due ${longDate(n.campaign.deadline)}.\n\nHow does that sound? Tell me if anything about the terms doesn't work for you.`
        : `Hi ${name},\n\nThanks for being clear about what you need. We can offer ${money(fee ?? 0)} for ${work}${control ? ", and you'd keep creative control within the brand's required points" : ""}.\n\nWould that work for you?`;
  }
}

/** Checks a message against the approved terms, including manager edits. */
function check(n: Negotiation, text: string): Draft["checks"] {
  const fee = n.draft?.fee ?? null;
  const allowed = new Set([n.cap, n.ask_fee, fee].filter((v): v is number => v !== null));
  if (n.draft?.audience === "creator") {
    allowed.clear();
    if (fee !== null) allowed.add(fee);
  }
  const figures = [...text.matchAll(/\$\s?([\d,]+)/g)].map((m) => Number(m[1].replace(/,/g, "")));
  const wrong = figures.filter((f) => !allowed.has(f));
  const withinCap = n.draft?.audience === "brand" || fee === null || fee <= n.cap;
  return [
    {
      label: "Within the brand's cap", passed: withinCap,
      detail: n.draft?.audience === "brand" ? "No new fee is offered to the creator" : fee === null ? "No fee in this message" : `${money(fee)} of ${money(n.cap)}`,
    },
    {
      label: "Figures match approved terms", passed: wrong.length === 0,
      detail: wrong.length ? `${wrong.map(money).join(", ")} isn't in the approved terms` : "Every amount matches",
    },
  ];
}

/* ---------- transitions ---------- */

const message = (sender: Message["sender"], text: string, intent: Intent | null = null, at = new Date().toISOString()): Message => ({
  id: uid("m"), sender, text, intent, created_at: at,
});

function start(campaign: Campaign, creator: Creator): Negotiation {
  const fee = Math.round((Math.max(creator.min_rate * 0.7, campaign.budget * 0.5)) / FEE_STEP) * FEE_STEP;
  const n: Negotiation = {
    id: uid("n"), creator, campaign, status: "needs_approval", turn: 0, cap: campaign.budget,
    opening_fee: null, current_fee: null, ask_fee: null, messages: [], preferences: [],
    interpretation: null, decision: null, draft: draftFor("creator", Math.min(fee, campaign.budget)),
    updated_at: new Date().toISOString(),
  };
  n.decision = chooseStrategy(n);
  return n;
}

function receive(n: Negotiation, text: string, at?: string) {
  const { reading, preferences } = readReply(text);
  n.turn += 1;
  n.messages.push(message("creator", text, reading.intent, at));
  n.interpretation = reading;
  for (const p of preferences) {
    n.preferences = [...n.preferences.filter((old) => old.key !== p.key), p];
  }
  if (reading.proposed_fee !== null) n.ask_fee = reading.proposed_fee;
  if (reading.confidence < 0.7) {
    n.status = "needs_intent";
    n.draft = null;
    return;
  }
  advance(n);
}

function approve(n: Negotiation, text: string, at?: string) {
  const draft = n.draft;
  if (!draft || draft.state !== "ready") throw new Error("This draft is still being checked.");
  const failed = check(n, text).find((c) => !c.passed);
  if (failed) throw new Error(`${failed.label}: ${failed.detail}. Change the message or write a new one.`);
  n.messages.push(message("manager", text, null, at));
  n.draft = null;
  if (draft.audience === "brand") {
    n.status = "waiting_brand";
    return;
  }
  if (n.interpretation?.intent === "ACCEPT") n.status = "agreed";
  else if (n.interpretation?.intent === "DECLINE") n.status = "declined";
  else {
    n.status = "waiting_creator";
    if (draft.fee !== null) {
      n.opening_fee ??= draft.fee;
      n.current_fee = draft.fee;
    }
  }
}

function finishDraft(n: Negotiation): string {
  if (!n.draft) throw new Error("There is no draft to write for this deal.");
  n.draft.text = writeDraft(n);
  n.draft.checks = check(n, n.draft.text);
  n.draft.state = "ready";
  return n.draft.text;
}

/* ---------- starting data ---------- */

function seed(): Store {
  const [glowup, pasta] = seedCampaigns;
  const creator = (id: string) => creators.find((c) => c.id === id)!;
  const play = (id: string, campaign: Campaign, who: string, hours: number, replies: string[]) => {
    const n = start(campaign, creator(who));
    n.id = id;
    let at = hours + replies.length * 3;
    finishDraft(n);
    approve(n, n.draft!.text, hoursAgo(at));
    replies.forEach((reply, i) => {
      at -= 3;
      receive(n, reply, hoursAgo(at));
      if (i < replies.length - 1 || isFinal(n)) {
        finishDraft(n);
        approve(n, n.draft!.text, hoursAgo(Math.max(0, at - 1)));
      }
    });
    n.updated_at = hoursAgo(hours);
    return n;
  };
  const isFinal = (n: Negotiation) =>
    n.interpretation?.intent === "ACCEPT" || n.interpretation?.intent === "DECLINE";

  return {
    campaigns: structuredClone(seedCampaigns),
    requests: [],
    negotiations: [
      play("maya", glowup, "c01", 1, ["I'm interested, but that's below my usual rate. I can do two Instagram reels for $900, and I'd like to keep creative control."]),
      play("sol", pasta, "c07", 2, ["Thanks for thinking of me! Who owns the videos afterwards, and can the brand run them as ads?"]),
      play("theo", glowup, "c02", 5, []),
      play("ines", glowup, "c03", 20, []),
      play("jo", pasta, "c04", 26, ["Could we do $600? I'd prefer a flat fee.", "Sounds good, happy to go ahead."]),
    ],
  };
}

/* ---------- offer intake ---------- */

const FORMATS = ["Instagram reel", "Instagram story", "TikTok video", "YouTube video"];
const NUMBERS: Record<string, number> = { one: 1, two: 2, three: 3, four: 4, five: 5, a: 1, an: 1 };

function parse(text: string): CampaignInput {
  const category = Object.keys(RELATED).find((c) => new RegExp(`\\b${c}\\b`, "i").test(text)) ?? "Lifestyle";
  const brand = text.match(/\bat ([A-Z][\w&]*(?: [A-Z&][\w]*)*)/)?.[1] ?? "";
  const deliverables = FORMATS.flatMap((format) => {
    const found = text.match(new RegExp(`(\\d+|one|two|three|four|five|an?)\\s+${format}s?`, "i"));
    return found ? [{ format, count: Number(found[1]) || NUMBERS[found[1].toLowerCase()] || 1 }] : [];
  });
  return {
    brand, title: brand ? `${brand} campaign` : "", category,
    objective: /\bsales|conversions?\b/i.test(text) ? "sales" : "awareness",
    budget: Number(text.match(/\$\s?([\d,]+)/)?.[1].replace(/,/g, "") ?? 0),
    deliverables: deliverables.length ? deliverables : [{ format: "Instagram reel", count: 1 }],
    // Left for the manager: the offer text gives no exact date we can trust.
    deadline: "",
    audience: text.match(/\b(women|men|adults)\s+\d{2}-\d{2}(?:\s+in the (US|UK))?/i)?.[0].replace(/\s+in the\s+/i, ", ") ?? "",
    allows_incentives: /\b(bonus|incentive|commission)\b/i.test(text),
  };
}

/* ---------- API ---------- */

export const sampleApi: Api = {
  async parseOffer(text) {
    await pause(600);
    return parse(text);
  },
  async createCampaign(input) {
    await pause();
    const store = load();
    const campaign = { ...input, id: uid("k"), created_at: new Date().toISOString() };
    store.campaigns.unshift(campaign);
    save(store);
    return campaign;
  },
  async listCampaigns() {
    await pause(150);
    return load().campaigns;
  },
  async matchCreators(campaignId) {
    await pause(400);
    const campaign = load().campaigns.find((c) => c.id === campaignId);
    if (!campaign) throw new Error("This offer doesn't exist. Choose another one or add a new offer.");
    return match(campaign);
  },
  async listNegotiations() {
    await pause(150);
    return load().negotiations.sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  },
  async getNegotiation(id) {
    await pause(150);
    return find(load(), id);
  },
  async startNegotiation(campaignId, creatorId) {
    await pause();
    const store = load();
    const existing = store.negotiations.find(
      (n) => n.campaign.id === campaignId && n.creator.id === creatorId && !isClosed(n.status),
    );
    if (existing) return existing;
    const campaign = store.campaigns.find((c) => c.id === campaignId);
    const creator = creators.find((c) => c.id === creatorId);
    if (!campaign || !creator) throw new Error("This offer or creator no longer exists.");
    const n = start(campaign, creator);
    store.negotiations.unshift(n);
    save(store);
    return n;
  },
  sendReply: (id, text, requestId) =>
    change(id, (n, store) => {
      if (store.requests.includes(requestId)) return;
      if (n.status !== "waiting_creator") throw new Error("This deal isn't waiting for a creator's reply.");
      store.requests.push(requestId);
      receive(n, text);
    }),
  confirmIntent: (id, intent) =>
    change(id, (n) => {
      if (!n.interpretation) throw new Error("There is no reply to confirm.");
      n.interpretation = { ...n.interpretation, intent, confidence: 1 };
      n.messages[n.messages.length - 1].intent = intent;
      advance(n);
    }),
  recordBrandDecision: (id, approvedCap) =>
    change(id, (n) => {
      if (approvedCap !== null && approvedCap < n.cap) {
        throw new Error(`The new cap must be at least the current ${money(n.cap)}.`);
      }
      n.messages.push(message("brand", approvedCap === null ? `We can't go above ${money(n.cap)}.` : `Approved, up to ${money(approvedCap)}.`));
      if (approvedCap !== null) n.cap = approvedCap;
      n.status = "needs_approval";
      n.draft = draftFor("creator", Math.min(n.cap, n.ask_fee ?? n.cap));
    }),
  approveDraft: (id, draftId, text) =>
    change(id, (n) => {
      if (n.draft?.id !== draftId) throw new Error("This draft was replaced. Review the latest one.");
      approve(n, text);
    }),
  rejectDraft: (id, draftId) =>
    change(id, (n) => {
      if (n.draft?.id !== draftId) throw new Error("This draft was replaced. Review the latest one.");
      n.draft = { ...n.draft, id: uid("d"), state: "needed", text: "", checks: [] };
    }),
  async streamDraft(id, signal) {
    const store = load();
    const text = finishDraft(find(store, id));
    const words = text.split(/(?<=\s)/);
    const encoder = new TextEncoder();
    const body = new ReadableStream<Uint8Array>({
      async start(controller) {
        for (const word of words) {
          if (signal?.aborted) return controller.close();
          controller.enqueue(encoder.encode(word));
          await pause(18);
        }
        const latest = load();
        finishDraft(find(latest, id));
        save(latest);
        controller.close();
      },
    });
    return new Response(body, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
  },
  async banditAnalytics() {
    await pause();
    return bandit;
  },
  async evaluation() {
    await pause();
    return evaluation;
  },
};
