import type { Deliverable, Intent, NegotiationStatus, Strategy } from "@/types";

export const money = (value: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);

export const compact = (value: number) =>
  new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 }).format(value);

export const percent = (value: number, digits = 0) => `${(value * 100).toFixed(digits)}%`;

export const shortDate = (iso: string) =>
  new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });

export const longDate = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("en-US", { month: "long", day: "numeric" });

export function ago(iso: string) {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  return `${Math.round(hours / 24)} d ago`;
}

export const listDeliverables = (items: Deliverable[]) =>
  items.map((d) => `${d.count} ${d.count === 1 ? d.format : `${d.format}s`.replace(/storys$/, "stories")}`).join(", ");

export const firstName = (name: string) => name.split(" ")[0];

export const INTENT_LABEL: Record<Intent, string> = {
  ACCEPT: "Accepted",
  DECLINE: "Declined",
  COUNTEROFFER: "Counteroffer",
  CLARIFICATION: "Question",
};

export const STRATEGY_LABEL: Record<Strategy, string> = {
  COMPENSATION_FOCUSED: "Higher guaranteed pay",
  CREATIVE_FREEDOM: "Creative freedom",
  LONG_TERM_PARTNERSHIP: "Long-term partnership",
  HYBRID_COMPENSATION: "Base pay plus bonus",
};

export const STATUS_LABEL: Record<NegotiationStatus, string> = {
  needs_approval: "Needs your approval",
  needs_intent: "Needs your reading",
  waiting_creator: "Waiting on creator",
  waiting_brand: "Waiting on brand",
  agreed: "Agreed",
  declined: "Declined",
};

export const needsManager = (status: NegotiationStatus) =>
  status === "needs_approval" || status === "needs_intent";

export const isClosed = (status: NegotiationStatus) =>
  status === "agreed" || status === "declined";

/** How clear a reply was. Words, because this is the model's own judgement and not a measured rate. */
export const certainty = (confidence: number) =>
  confidence >= 0.9 ? "Clear reply" : confidence >= 0.7 ? "Mixed signals" : "Unclear reply";
