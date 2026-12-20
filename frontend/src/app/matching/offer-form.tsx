"use client";

import { Plus, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { SAMPLE_OFFER } from "@/lib/sample/data";
import { errorMessage } from "@/lib/use-resource";
import type { Campaign, CampaignInput, Objective } from "@/types";

const CATEGORIES = [
  "Skincare", "Beauty", "Fashion", "Wellness", "Food", "Fitness", "Outdoors", "Travel",
  "Lifestyle", "Parenting", "Technology", "Gaming", "Finance", "Education", "Entertainment",
  "Alcohol",
];
const FORMATS = ["Instagram reel", "Instagram story", "TikTok video", "YouTube video"];
const OBJECTIVES: { value: Objective; label: string }[] = [
  { value: "awareness", label: "Reach new people" },
  { value: "sales", label: "Drive sales" },
  { value: "content", label: "Get content to reuse" },
];
const field =
  "h-10 w-full rounded-lg border border-input bg-card px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring";

export function OfferForm({ onCreated }: { onCreated: (campaign: Campaign) => void }) {
  const [text, setText] = useState("");
  const [details, setDetails] = useState<CampaignInput | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(task: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await task();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  const set = <K extends keyof CampaignInput>(key: K, value: CampaignInput[K]) =>
    setDetails((d) => d && { ...d, [key]: value });

  const problem = (error: string | null) =>
    error && <p role="alert" className="rounded-xl bg-coral-wash p-3 text-sm text-coral-ink">{error}</p>;

  if (!details) {
    return (
      <form
        className="max-w-3xl space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          run(async () => setDetails(await api.parseOffer(text)));
        }}
      >
        <div className="space-y-2">
          <Label htmlFor="offer">Brand&apos;s message</Label>
          <Textarea
            id="offer"
            rows={12}
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="bg-card text-base"
            aria-describedby="offer-help"
          />
          <p id="offer-help" className="text-sm text-muted-foreground">
            Use made-up or public offers only. Leave out email addresses and phone numbers.
          </p>
        </div>
        {problem(error)}
        <div className="flex flex-wrap gap-3">
          <Button type="submit" className="h-10 px-4" disabled={busy || text.trim().length < 20}>
            {busy ? "Reading offer…" : "Read offer"}
          </Button>
          <Button type="button" variant="outline" className="h-10 px-4" onClick={() => setText(SAMPLE_OFFER)}>
            Use a sample offer
          </Button>
        </div>
      </form>
    );
  }

  return (
    <form
      className="max-w-3xl space-y-5"
      onSubmit={(e) => {
        e.preventDefault();
        run(async () => onCreated(await api.createCampaign(details)));
      }}
    >
      <p className="text-muted-foreground">Check these details and fill in anything missing. Matching and budget limits depend on them.</p>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="title" label="Campaign name">
          <Input id="title" required className={field} value={details.title} onChange={(e) => set("title", e.target.value)} />
        </Field>
        <Field id="brand" label="Brand">
          <Input id="brand" required className={field} value={details.brand} onChange={(e) => set("brand", e.target.value)} />
        </Field>
        <Field id="budget" label="Most the brand will pay (USD)">
          <Input id="budget" type="number" min={1} step={1} required className={field} value={details.budget || ""} onChange={(e) => set("budget", Number(e.target.value))} />
        </Field>
        <Field id="deadline" label="Deadline">
          <Input id="deadline" type="date" required className={field} value={details.deadline} onChange={(e) => set("deadline", e.target.value)} />
        </Field>
        <Field id="category" label="Product type">
          <select id="category" className={field} value={details.category} onChange={(e) => set("category", e.target.value)}>
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
        </Field>
        <Field id="objective" label="Goal">
          <select id="objective" className={field} value={details.objective} onChange={(e) => set("objective", e.target.value as Objective)}>
            {OBJECTIVES.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </Field>
      </div>
      <Field id="audience" label="Who it's for">
        <Input id="audience" className={field} value={details.audience} onChange={(e) => set("audience", e.target.value)} />
      </Field>
      <fieldset className="space-y-2">
        <legend className="mb-2 text-sm font-medium">What the creator makes</legend>
        {details.deliverables.map((d, i) => {
          const update = (next: typeof d) =>
            set("deliverables", details.deliverables.map((old, j) => (j === i ? next : old)));
          return (
            <div key={i} className="flex gap-2">
              <Input aria-label="How many" type="number" min={1} required className={`${field} w-20`} value={d.count || ""} onChange={(e) => update({ ...d, count: Number(e.target.value) })} />
              <select aria-label="Format" className={field} value={d.format} onChange={(e) => update({ ...d, format: e.target.value })}>
                {FORMATS.map((f) => <option key={f}>{f}</option>)}
              </select>
              <Button
                type="button" variant="ghost" className="size-10" aria-label={`Remove ${d.format}`}
                disabled={details.deliverables.length === 1}
                onClick={() => set("deliverables", details.deliverables.filter((_, j) => j !== i))}
              >
                <X />
              </Button>
            </div>
          );
        })}
        <Button type="button" variant="ghost" onClick={() => set("deliverables", [...details.deliverables, { format: FORMATS[0], count: 1 }])}>
          <Plus /> Add another format
        </Button>
      </fieldset>
      <label className="flex items-center gap-2.5 text-sm">
        <input
          type="checkbox" className="size-4 accent-primary" checked={details.allows_incentives}
          onChange={(e) => set("allows_incentives", e.target.checked)}
        />
        The brand is open to a performance bonus
      </label>
      {problem(error)}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" className="h-10 px-4" disabled={busy}>
          {busy ? "Finding creators…" : "Find creators"}
        </Button>
        <Button type="button" variant="outline" className="h-10 px-4" onClick={() => setDetails(null)}>
          Edit the message
        </Button>
      </div>
    </form>
  );
}

function Field({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}
