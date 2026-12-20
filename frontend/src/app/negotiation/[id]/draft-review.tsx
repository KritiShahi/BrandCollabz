"use client";

import { useCompletion } from "@ai-sdk/react";
import { Check, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { firstName } from "@/lib/format";
import { errorMessage } from "@/lib/use-resource";
import type { Draft, Negotiation } from "@/types";
import type { Act } from "./workspace";

/**
 * Streams a draft, then lets the manager edit and approve it. Approval stays
 * disabled until the server has checked and saved the finished draft.
 */
export function DraftReview({
  deal, draft, busy, act, onWritten,
}: {
  deal: Negotiation;
  draft: Draft;
  busy: boolean;
  act: Act;
  onWritten: (deal: Negotiation) => void;
}) {
  const [edited, setEdited] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const started = useRef(false);

  const { completion, complete } = useCompletion({
    id: draft.id,
    streamProtocol: "text",
    fetch: (_url, init) => api.streamDraft(deal.id, init?.signal),
    onFinish: async () => {
      try {
        onWritten(await api.getNegotiation(deal.id));
      } catch (e) {
        setFailure(errorMessage(e));
      }
    },
    onError: (e) => setFailure(errorMessage(e)),
  });

  useEffect(() => {
    if (draft.state !== "needed" || started.current) return;
    started.current = true;
    void complete("");
  }, [draft.state, complete]);

  const ready = draft.state === "ready";
  const text = edited ?? (ready ? draft.text : completion);
  const recipient = draft.audience === "brand" ? deal.campaign.brand : firstName(deal.creator.name);

  return (
    <section className="rounded-2xl border-2 border-coral bg-card p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg">Draft to {recipient}</h2>
        <p role="status" className="text-sm text-muted-foreground">
          {failure ? "" : ready ? "Checked. Edit it if you like." : "Writing and checking…"}
        </p>
      </div>
      {draft.audience === "brand" && (
        <p className="mt-1 text-sm">
          {firstName(deal.creator.name)}&apos;s ask is above the brand&apos;s cap, so {deal.campaign.brand} has to decide first.
        </p>
      )}
      {failure ? (
        <div role="alert" className="mt-4 rounded-xl bg-coral-wash p-4 text-sm">
          <p className="text-coral-ink">{failure}</p>
          <Button
            variant="outline" className="mt-3"
            onClick={() => {
              setFailure(null);
              void complete("");
            }}
          >
            Write it again
          </Button>
        </div>
      ) : (
        <>
          <Textarea
            aria-label={`Draft to ${recipient}`}
            className="mt-3 min-h-48 bg-background text-base"
            value={text}
            readOnly={!ready}
            onChange={(e) => setEdited(e.target.value)}
          />
          {ready && (
            <ul className="mt-3 space-y-1 text-sm">
              {draft.checks.map((c) => (
                <li key={c.label} className="flex items-start gap-2">
                  {c.passed ? (
                    <Check aria-label="Passed" className="mt-0.5 size-4 shrink-0 text-teal-ink" />
                  ) : (
                    <X aria-label="Failed" className="mt-0.5 size-4 shrink-0 text-coral-ink" />
                  )}
                  <span>
                    {c.label}. <span className="text-muted-foreground">{c.detail}</span>
                  </span>
                </li>
              ))}
              {edited !== null && edited !== draft.text && (
                <li className="text-muted-foreground">Your edits are checked again when you approve.</li>
              )}
            </ul>
          )}
          <div className="mt-4 flex flex-wrap gap-3">
            <Button
              className="h-10 px-4"
              disabled={!ready || busy || !text.trim()}
              onClick={() => act(() => api.approveDraft(deal.id, draft.id, text))}
            >
              Approve message
            </Button>
            <Button
              variant="outline" className="h-10 px-4" disabled={!ready || busy}
              onClick={() => act(() => api.rejectDraft(deal.id, draft.id))}
            >
              Write a new one
            </Button>
          </div>
        </>
      )}
    </section>
  );
}
