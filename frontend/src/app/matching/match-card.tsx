import { ChevronDown } from "lucide-react";
import { Avatar } from "@/components/badges";
import { Button } from "@/components/ui/button";
import { compact, firstName, money, percent, shortDate } from "@/lib/format";
import type { Match } from "@/types";

export function MatchCard({
  match, defaultOpen, starting, disabled, onStart,
}: {
  match: Match;
  defaultOpen: boolean;
  starting: boolean;
  disabled: boolean;
  onStart: () => void;
}) {
  const { creator, score, components, reason } = match;
  return (
    <li className="rounded-2xl border bg-card p-5">
      <div className="flex flex-wrap items-start gap-x-4 gap-y-3">
        <Avatar name={creator.name} className="size-13" />
        <div className="min-w-0 flex-1 basis-64">
          <h3 className="text-xl">{creator.name}</h3>
          <p className="text-sm text-muted-foreground">{creator.bio}</p>
          <p className="mt-2">{reason}</p>
          <dl className="tabular mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
            <Fact label="Followers" value={compact(creator.followers)} />
            <Fact label="Engagement" value={percent(creator.engagement_rate, 1)} />
            {creator.average_views != null && <Fact label="Views per post" value={compact(creator.average_views)} />}
            <Fact label="Usual rate" value={money(creator.usual_rate)} />
            <Fact label="Free from" value={shortDate(creator.available_from)} />
          </dl>
        </div>
        <div className="flex items-center gap-5 sm:flex-col sm:items-end sm:gap-3">
          <p className="tabular text-sm text-muted-foreground">
            <span className="font-heading text-3xl font-semibold text-foreground">{score}</span> of 100
          </p>
          <Button className="h-10 px-4" onClick={onStart} disabled={disabled}>
            {starting ? "Opening deal…" : "Open deal"}
          </Button>
        </div>
      </div>
      <details className="group mt-4 border-t pt-3" open={defaultOpen}>
        <summary className="flex cursor-pointer list-none items-center gap-1.5 rounded-md text-sm font-semibold text-primary outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
          How {firstName(creator.name)} scored
          <ChevronDown aria-hidden className="size-4 transition-transform group-open:rotate-180" />
        </summary>
        <ul className="mt-4 grid gap-x-8 gap-y-3.5 sm:grid-cols-2">
          {components.map((c) => (
            <li key={c.key} className="text-sm">
              <div className="flex justify-between gap-3">
                <span className="font-semibold">{c.label}</span>
                <span className="tabular">{c.points} of {c.weight}</span>
              </div>
              <div className="my-1.5 h-1.5 rounded-full bg-secondary">
                <div
                  className={c.missing ? "h-full rounded-full bg-input" : "h-full rounded-full bg-primary"}
                  style={{ width: `${(c.points / c.weight) * 100}%` }}
                />
              </div>
              <p className="text-muted-foreground">
                {c.note}
                {c.missing && ". Scored as neutral."}
              </p>
            </li>
          ))}
        </ul>
      </details>
    </li>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-1.5">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  );
}
