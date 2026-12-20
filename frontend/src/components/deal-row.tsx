import Link from "next/link";
import { ago, firstName, money } from "@/lib/format";
import type { Negotiation } from "@/types";
import { Avatar, StatusBadge } from "./badges";
import { DealLine } from "./deal-line";

/** One plain sentence on what happened last. */
export function headline(n: Negotiation) {
  const name = firstName(n.creator.name);
  switch (n.status) {
    case "agreed":
      return `Agreed at ${money(n.current_fee ?? 0)}`;
    case "declined":
      return `${name} declined`;
    case "waiting_creator":
      return `${money(n.current_fee ?? 0)} offered, waiting on ${name}`;
    case "waiting_brand":
      return `Asked ${n.campaign.brand} about ${money(n.ask_fee ?? 0)}`;
    case "needs_intent":
      return `${name} replied, and the meaning isn't clear`;
  }
  if (n.messages.at(-1)?.sender === "brand") return `${n.campaign.brand} answered about the budget`;
  switch (n.interpretation?.intent) {
    case "ACCEPT":
      return `${name} said yes`;
    case "DECLINE":
      return `${name} declined`;
    case "CLARIFICATION":
      return `${name} asked a question`;
    case "COUNTEROFFER":
      return n.ask_fee === null ? `${name} asked for different terms` : `${name} asked for ${money(n.ask_fee)}`;
    default:
      return `First offer to ${name} is ready to review`;
  }
}

export function DealRow({ deal }: { deal: Negotiation }) {
  return (
    <Link
      href={`/negotiation/${deal.id}`}
      className="grid items-center gap-x-5 gap-y-3 rounded-2xl border bg-card p-4 outline-none transition-colors hover:border-primary/50 focus-visible:ring-2 focus-visible:ring-ring sm:grid-cols-[minmax(0,1fr)_10rem_10.5rem]"
    >
      <span className="flex min-w-0 items-center gap-3.5">
        <Avatar name={deal.creator.name} />
        <span className="min-w-0">
          <span className="block font-heading text-lg leading-tight font-semibold">{headline(deal)}</span>
          <span className="block truncate text-sm text-muted-foreground">
            {deal.creator.name} for {deal.campaign.title}, {ago(deal.updated_at)}
          </span>
        </span>
      </span>
      <span className="hidden sm:block">
        <DealLine deal={deal} compact />
      </span>
      <span className="justify-self-start sm:justify-self-end">
        <StatusBadge status={deal.status} />
      </span>
    </Link>
  );
}
