"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { LoadError, Loading, PageHeader } from "@/components/states";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { listDeliverables, money, shortDate } from "@/lib/format";
import { errorMessage, useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";
import { MatchCard } from "./match-card";
import { OfferForm } from "./offer-form";

export function Matching() {
  const campaigns = useResource("campaigns", api.listCampaigns);
  const [selected, setSelected] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  if (campaigns.state.status === "loading") {
    return (
      <>
        <PageHeader title="Match creators" />
        <Loading label="Loading brand offers" />
      </>
    );
  }
  if (campaigns.state.status === "error") {
    return (
      <>
        <PageHeader title="Match creators" />
        <LoadError message={campaigns.state.message} onRetry={campaigns.retry} />
      </>
    );
  }

  const list = campaigns.state.data;
  const showForm = adding || list.length === 0;
  const campaignId = selected ?? list[0]?.id;

  return (
    <>
      <PageHeader
        title={showForm ? "New brand offer" : "Match creators"}
        action={
          showForm ? (
            list.length > 0 && (
              <Button variant="outline" className="h-10 px-4" onClick={() => setAdding(false)}>
                Back to matches
              </Button>
            )
          ) : (
            <Button className="h-10 px-4" onClick={() => setAdding(true)}>
              New brand offer
            </Button>
          )
        }
      >
        {showForm
          ? "Paste what the brand sent. You can correct the details before matching."
          : "Choose an offer to see who fits it, and why."}
      </PageHeader>
      {showForm ? (
        <OfferForm
          onCreated={(campaign) => {
            campaigns.update([campaign, ...list]);
            setSelected(campaign.id);
            setAdding(false);
          }}
        />
      ) : (
        <>
          <div role="group" aria-label="Brand offers" className="mb-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {list.map((c) => (
              <button
                key={c.id}
                aria-pressed={c.id === campaignId}
                onClick={() => setSelected(c.id)}
                className={cn(
                  "rounded-2xl border-2 border-transparent bg-card p-4 text-left shadow-[0_0_0_1px_var(--border)] outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  c.id === campaignId && "border-primary shadow-none",
                )}
              >
                <span className="block font-heading text-lg font-semibold">{c.title}</span>
                <span className="mt-1 block text-sm text-muted-foreground">
                  {c.brand}, {money(c.budget)} for {listDeliverables(c.deliverables)}, due {shortDate(c.deadline)}
                </span>
              </button>
            ))}
          </div>
          <Matches campaignId={campaignId} />
        </>
      )}
    </>
  );
}

function Matches({ campaignId }: { campaignId: string }) {
  const router = useRouter();
  const { state, retry } = useResource(`match-${campaignId}`, () => api.matchCreators(campaignId));
  const [starting, setStarting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (state.status === "loading") return <Loading label="Matching creators" />;
  if (state.status === "error") return <LoadError message={state.message} onRetry={retry} />;

  const { matches, excluded } = state.data;

  async function open(creatorId: string) {
    setStarting(creatorId);
    setError(null);
    try {
      const deal = await api.startNegotiation(campaignId, creatorId);
      router.push(`/negotiation/${deal.id}`);
    } catch (e) {
      setError(errorMessage(e));
      setStarting(null);
    }
  }

  return (
    <>
      {error && <p role="alert" className="mb-4 rounded-xl bg-coral-wash p-3 text-sm text-coral-ink">{error}</p>}
      <h2 className="mb-3 text-lg">
        {matches.length === 0
          ? "No creators fit this offer"
          : `${matches.length} ${matches.length === 1 ? "creator fits" : "creators fit"} this offer`}
      </h2>
      <ol className="space-y-3">
        {matches.map((match, i) => (
          <MatchCard
            key={match.creator.id}
            match={match}
            defaultOpen={i === 0}
            starting={starting === match.creator.id}
            disabled={starting !== null}
            onStart={() => open(match.creator.id)}
          />
        ))}
      </ol>
      {excluded.length > 0 && (
        <section className="mt-9">
          <h2 className="mb-3 text-lg">Ruled out</h2>
          <ul className="divide-y rounded-2xl border bg-card">
            {excluded.map(({ creator, reason }) => (
              <li key={creator.id} className="flex flex-wrap justify-between gap-x-6 gap-y-1 px-5 py-3 text-sm">
                <span className="font-semibold">{creator.name}</span>
                <span className="text-muted-foreground">{reason}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
