"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { firstName, money } from "@/lib/format";
import type { Negotiation } from "@/types";
import type { Act } from "./workspace";

interface Props {
  deal: Negotiation;
  busy: boolean;
  act: Act;
}

export function ReplyBox({ deal, busy, act }: Props) {
  const [text, setText] = useState("");
  const requestId = useRef<string | null>(null);
  const name = firstName(deal.creator.name);
  const within = Math.round((deal.cap * 0.9) / 50) * 50;
  const over = Math.round((deal.cap * 1.4) / 50) * 50;
  const examples = [
    { label: "Asks for more", text: `I'm interested, but that's below my usual rate. I could do it for ${money(within)}, and I'd like to keep creative control.` },
    { label: "Asks above the cap", text: `Thanks! For this much work I'd need ${money(over)}.` },
    { label: "Asks a question", text: "Before I decide, who owns the videos once they're posted?" },
    { label: "Says yes", text: "That sounds great, happy to go ahead. I'd love to talk about future campaigns too." },
    { label: "Says no", text: "Thanks for asking, but this is not a fit for me right now." },
  ];

  return (
    <form
      className="rounded-2xl border bg-card p-5"
      onSubmit={(e) => {
        e.preventDefault();
        // Reused on a retry, so one reply never counts as two turns.
        requestId.current ??= crypto.randomUUID();
        const id = requestId.current;
        void act(() => api.sendReply(deal.id, text, id));
      }}
    >
      <Label htmlFor="reply" className="font-heading text-lg font-semibold">
        Add {name}&apos;s reply
      </Label>
      <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted-foreground">Try one:</span>
        {examples.map((e) => (
          <button
            key={e.label} type="button"
            onClick={() => {
              setText(e.text);
              requestId.current = null;
            }}
            className="rounded-full bg-secondary px-3 py-1 font-semibold text-secondary-foreground outline-none hover:bg-border focus-visible:ring-2 focus-visible:ring-ring"
          >
            {e.label}
          </button>
        ))}
      </div>
      <Textarea
        id="reply" rows={4} value={text} className="mt-3 bg-background text-base"
        onChange={(e) => {
          setText(e.target.value);
          requestId.current = null;
        }}
      />
      <Button type="submit" className="mt-3 h-10 px-4" disabled={busy || !text.trim()}>
        {busy ? "Reading reply…" : "Read reply"}
      </Button>
    </form>
  );
}

export function BrandDecision({ deal, busy, act }: Props) {
  const [cap, setCap] = useState(String(deal.ask_fee ?? deal.cap));
  return (
    <form
      className="rounded-2xl border bg-card p-5"
      onSubmit={(e) => {
        e.preventDefault();
        void act(() => api.recordBrandDecision(deal.id, Number(cap)));
      }}
    >
      <h2 className="text-lg">What did {deal.campaign.brand} decide?</h2>
      <div className="mt-4 flex flex-wrap items-end gap-3">
        <div className="space-y-2">
          <Label htmlFor="cap">New most they&apos;ll pay (USD)</Label>
          <Input
            id="cap" type="number" min={deal.cap} step={1} required value={cap}
            onChange={(e) => setCap(e.target.value)} className="h-10 w-44 bg-background"
          />
        </div>
        <Button type="submit" className="h-10 px-4" disabled={busy}>
          Save new cap
        </Button>
        <Button
          type="button" variant="outline" className="h-10 px-4" disabled={busy}
          onClick={() => act(() => api.recordBrandDecision(deal.id, null))}
        >
          They kept {money(deal.cap)}
        </Button>
      </div>
    </form>
  );
}
