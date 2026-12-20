"use client";

import { useState } from "react";
import { Avatar, IntentBadge, StatusBadge } from "@/components/badges";
import { DealLine } from "@/components/deal-line";
import { headline } from "@/components/deal-row";
import { LoadError, Loading } from "@/components/states";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { INTENT_LABEL, ago, firstName, isClosed, listDeliverables, shortDate } from "@/lib/format";
import { errorMessage, useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";
import type { Intent, Message, Negotiation } from "@/types";
import { BrandDecision, ReplyBox } from "./composers";
import { DealPanel } from "./deal-panel";
import { DraftReview } from "./draft-review";

export type Act = (task: () => Promise<Negotiation>) => Promise<void>;

export function Workspace({ id }: { id: string }) {
  const { state, retry, update } = useResource(`deal-${id}`, () => api.getNegotiation(id));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (state.status === "loading") return <Loading label="Loading deal" rows={4} />;
  if (state.status === "error") return <LoadError message={state.message} onRetry={retry} />;

  const deal = state.data;
  const act: Act = async (task) => {
    setBusy(true);
    setError(null);
    try {
      update(await task());
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <header className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <Avatar name={deal.creator.name} className="size-13" />
        <div className="min-w-0 flex-1 basis-64">
          <h1 className="text-2xl md:text-3xl">{headline(deal)}</h1>
          <p className="text-muted-foreground">
            {deal.creator.name} for {deal.campaign.title}: {listDeliverables(deal.campaign.deliverables)}, due{" "}
            {shortDate(deal.campaign.deadline)}
          </p>
        </div>
        <StatusBadge status={deal.status} />
      </header>

      <section aria-label="Where the deal stands" className="mt-6 rounded-2xl border bg-card px-6 sm:px-10">
        <DealLine deal={deal} />
      </section>

      <div className="mt-6 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section aria-label="Conversation" className="space-y-4">
          <h2 className="text-lg">Conversation</h2>
          {deal.messages.length === 0 && (
            <p className="text-sm text-muted-foreground">Nothing has been said yet. Review the first offer below.</p>
          )}
          <ol className="space-y-4">
            {deal.messages.map((m) => (
              <Bubble key={m.id} message={m} deal={deal} />
            ))}
          </ol>
          {error && (
            <p role="alert" className="rounded-xl bg-coral-wash p-3 text-sm text-coral-ink">{error}</p>
          )}
          {deal.status === "needs_intent" && <ConfirmIntent deal={deal} busy={busy} act={act} />}
          {deal.status === "needs_approval" && deal.draft && (
            <DraftReview key={deal.draft.id} deal={deal} draft={deal.draft} busy={busy} act={act} onWritten={update} />
          )}
          {deal.status === "waiting_creator" && <ReplyBox key={deal.turn} deal={deal} busy={busy} act={act} />}
          {deal.status === "waiting_brand" && <BrandDecision deal={deal} busy={busy} act={act} />}
          {isClosed(deal.status) && (
            <p className="rounded-2xl bg-secondary p-4 text-sm">
              {deal.status === "agreed"
                ? "Agreed in principle. This is not a contract, so the brand still needs to sign off."
                : "This deal is closed. You can match another creator to the same offer."}
            </p>
          )}
        </section>
        <DealPanel deal={deal} />
      </div>
    </>
  );
}

function Bubble({ message, deal }: { message: Message; deal: Negotiation }) {
  const mine = message.sender === "manager";
  const who = mine ? "You" : message.sender === "brand" ? deal.campaign.brand : deal.creator.name;
  return (
    <li className={cn("max-w-[88%]", mine && "ml-auto")}>
      <p className={cn("mb-1 flex items-center gap-2 text-xs text-muted-foreground", mine && "justify-end")}>
        <span className="font-semibold text-foreground">{who}</span>
        {ago(message.created_at)}
        {message.intent && <IntentBadge intent={message.intent} />}
      </p>
      <p
        className={cn(
          "rounded-2xl px-4 py-3 whitespace-pre-line",
          mine ? "rounded-tr-sm bg-secondary" : "rounded-tl-sm border bg-card",
        )}
      >
        {message.text}
      </p>
    </li>
  );
}

function ConfirmIntent({ deal, busy, act }: { deal: Negotiation; busy: boolean; act: Act }) {
  const intents: Intent[] = ["ACCEPT", "COUNTEROFFER", "CLARIFICATION", "DECLINE"];
  return (
    <section className="rounded-2xl border-2 border-coral bg-card p-5">
      <h2 className="text-lg">What did {firstName(deal.creator.name)} mean?</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        This reply could be read more than one way. Choose one to continue.
      </p>
      <div className="mt-4 flex flex-wrap gap-2">
        {intents.map((intent) => (
          <Button
            key={intent} variant="outline" className="h-10 px-4" disabled={busy}
            onClick={() => act(() => api.confirmIntent(deal.id, intent))}
          >
            {INTENT_LABEL[intent]}
          </Button>
        ))}
      </div>
    </section>
  );
}
