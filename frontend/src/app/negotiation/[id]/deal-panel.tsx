import { ChevronDown } from "lucide-react";
import { IntentBadge } from "@/components/badges";
import { STRATEGY_LABEL, certainty, firstName, money } from "@/lib/format";
import type { Decision, Negotiation } from "@/types";

export function DealPanel({ deal }: { deal: Negotiation }) {
  const reading = deal.interpretation;
  const name = firstName(deal.creator.name);
  return (
    <aside aria-label="Deal details" className="divide-y rounded-2xl border bg-card lg:sticky lg:top-6">
      {reading && (
        <Section title="Latest reply">
          <div className="flex flex-wrap items-center gap-2">
            <IntentBadge intent={reading.intent} />
            <span className="text-sm text-muted-foreground">{certainty(reading.confidence)}</span>
          </div>
          <dl className="mt-3 space-y-1.5 text-sm">
            {reading.proposed_fee !== null && <Row label="Asked for" value={money(reading.proposed_fee)} />}
            {reading.objections.length > 0 && <Row label="Concern" value={reading.objections.join(", ")} />}
            {reading.questions.length > 0 && <Row label="Question" value={reading.questions.join(" ")} />}
            {reading.future_interest && <Row label="Future work" value="Interested, not promised" />}
          </dl>
        </Section>
      )}
      {deal.decision && <Strategy decision={deal.decision} />}
      <Section title={`What ${name} wants`}>
        {deal.preferences.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nothing on record yet. Preferences appear as {name} states them.</p>
        ) : (
          <ul className="space-y-3 text-sm">
            {deal.preferences.map((p) => (
              <li key={p.key}>
                <p className="font-semibold">
                  {p.label}
                  {p.evidence_type === "inferred" && (
                    <span className="font-normal text-muted-foreground">
                      {" "}(our guess)
                    </span>
                  )}
                </p>
                {p.supporting_quote && (
                  <blockquote className="mt-1 rounded-lg bg-muted px-3 py-2 text-muted-foreground">
                    &ldquo;{p.supporting_quote}&rdquo;
                  </blockquote>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>
      <Section title="Limits">
        <dl className="space-y-1.5 text-sm">
          <Row label="Brand's cap" value={money(deal.cap)} />
          {deal.current_fee !== null && <Row label="Left under the cap" value={money(deal.cap - deal.current_fee)} />}
          <Row label={`${name}'s usual rate`} value={money(deal.creator.usual_rate)} />
          <Row label="Performance bonus" value={deal.campaign.allows_incentives ? "Allowed" : "Not allowed"} />
        </dl>
      </Section>
    </aside>
  );
}

function Strategy({ decision }: { decision: Decision }) {
  const top = Math.max(...decision.scores.map((s) => s.expected + s.uncertainty), 0.01);
  const ranked = [...decision.scores].sort((a, b) => b.expected + b.uncertainty - a.expected - a.uncertainty);
  return (
    <Section title="Suggested approach">
      <p className="font-heading text-xl font-semibold text-primary">{STRATEGY_LABEL[decision.strategy]}</p>
      <p className="mt-1 text-sm">{decision.reason}</p>
      <details className="group mt-3">
        <summary className="flex cursor-pointer list-none items-center gap-1.5 rounded-md text-sm font-semibold text-primary outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
          See scores
          <ChevronDown aria-hidden className="size-4 transition-transform group-open:rotate-180" />
        </summary>
        {ranked.length === 0 ? (
          <p className="mt-2 text-sm text-muted-foreground">
            Sample mode picks an approach with simple rules, so there are no scores to show.
          </p>
        ) : (
          <>
            <ul className="mt-3 space-y-2.5 text-sm">
              {ranked.map((s) => (
                <li key={s.strategy} className={s.feasible ? undefined : "opacity-60"}>
                  <div className="flex justify-between gap-2">
                    <span>{STRATEGY_LABEL[s.strategy]}</span>
                    <span className="tabular font-semibold">
                      {s.feasible ? (s.expected + s.uncertainty).toFixed(2) : "Not allowed"}
                    </span>
                  </div>
                  {s.feasible && (
                    <div className="mt-1 flex h-1.5 overflow-hidden rounded-full bg-secondary">
                      <div className="bg-primary" style={{ width: `${(Math.max(0, s.expected) / top) * 100}%` }} />
                      <div className="bg-[#c3a3cd]" style={{ width: `${(s.uncertainty / top) * 100}%` }} />
                    </div>
                  )}
                </li>
              ))}
            </ul>
            <p className="mt-3 text-xs text-muted-foreground">
              {decision.scores.some((s) => s.uncertainty > 0)
                ? "Dark: expected result. Light: added for approaches tried less often."
                : "Expected result for each approach, learned from simulated deals."}{" "}
              Policy {decision.policy_version}.
            </p>
          </>
        )}
      </details>
    </Section>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="p-5">
      <h2 className="mb-2.5 text-sm text-muted-foreground">{title}</h2>
      {children}
    </section>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="tabular text-right font-semibold">{value}</dd>
    </div>
  );
}
