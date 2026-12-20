"use client";

import Link from "next/link";
import { useState } from "react";
import { Avatar, IntentBadge, StatusBadge } from "@/components/badges";
import { Empty, LoadError, Loading, PageHeader } from "@/components/states";
import { api } from "@/lib/api";
import { ago, money, percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";
import type { Intent, Negotiation } from "@/types";

const FILTERS: { value: Intent | "ALL"; label: string }[] = [
  { value: "ALL", label: "All" },
  { value: "COUNTEROFFER", label: "Counteroffers" },
  { value: "CLARIFICATION", label: "Questions" },
  { value: "ACCEPT", label: "Accepted" },
  { value: "DECLINE", label: "Declined" },
];

const lastReply = (n: Negotiation) => n.messages.findLast((m) => m.sender === "creator");

export function InboxList() {
  const { state, retry } = useResource("negotiations", api.listNegotiations);
  const [filter, setFilter] = useState<Intent | "ALL">("ALL");

  const replies = state.status === "ready" ? state.data.filter(lastReply) : [];
  const shown = replies.filter((n) => filter === "ALL" || lastReply(n)?.intent === filter);

  return (
    <>
      <PageHeader title="Inbox">The latest reply from each creator, and what it means for the deal.</PageHeader>
      <div role="group" aria-label="Filter replies" className="mb-5 flex flex-wrap gap-2">
        {FILTERS.map(({ value, label }) => (
          <button
            key={value}
            aria-pressed={filter === value}
            onClick={() => setFilter(value)}
            className={cn(
              "rounded-full border bg-card px-3.5 py-1.5 text-sm font-semibold outline-none focus-visible:ring-2 focus-visible:ring-ring",
              filter === value && "border-primary bg-primary text-primary-foreground",
            )}
          >
            {label}
          </button>
        ))}
      </div>
      {state.status === "loading" && <Loading label="Loading replies" />}
      {state.status === "error" && <LoadError message={state.message} onRetry={retry} />}
      {state.status === "ready" && shown.length === 0 && (
        <Empty title={filter === "ALL" ? "No replies yet" : "No replies of this kind"}>
          {filter === "ALL"
            ? "Replies appear here once a creator answers an offer."
            : "Choose All to see every reply."}
        </Empty>
      )}
      <ul className="space-y-3">
        {shown.map((n) => (
          <Reply key={n.id} deal={n} />
        ))}
      </ul>
    </>
  );
}

function Reply({ deal }: { deal: Negotiation }) {
  const reply = lastReply(deal)!;
  const reading = deal.interpretation;
  const facts = [
    reading?.proposed_fee ? `Asked for ${money(reading.proposed_fee)}` : null,
    reading?.objections.length ? `Concern: ${reading.objections.join(", ").toLowerCase()}` : null,
    reading ? `${percent(reading.confidence)} sure of this reading` : null,
  ].filter(Boolean);
  return (
    <li>
      <Link
        href={`/negotiation/${deal.id}`}
        className="flex gap-4 rounded-2xl border bg-card p-5 outline-none transition-colors hover:border-primary/50 focus-visible:ring-2 focus-visible:ring-ring"
      >
        <Avatar name={deal.creator.name} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <p className="font-heading text-lg font-semibold">{deal.creator.name}</p>
            {reply.intent && <IntentBadge intent={reply.intent} />}
            <span className="ml-auto text-sm text-muted-foreground">{ago(reply.created_at)}</span>
          </div>
          <p className="mt-1.5 line-clamp-2 max-w-3xl">{reply.text}</p>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted-foreground">
            <StatusBadge status={deal.status} />
            {facts.map((fact) => (
              <span key={fact}>{fact}</span>
            ))}
          </div>
        </div>
      </Link>
    </li>
  );
}
