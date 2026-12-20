"use client";

import Link from "next/link";
import { DealRow } from "@/components/deal-row";
import { Empty, LoadError, Loading, PageHeader } from "@/components/states";
import { buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api";
import { isClosed, needsManager } from "@/lib/format";
import { useResource } from "@/lib/use-resource";
import type { Negotiation } from "@/types";

export function Today() {
  const { state, retry } = useResource("negotiations", api.listNegotiations);
  const newOffer = (
    <Link href="/matching" className={buttonVariants({ className: "h-10 px-4" })}>
      New brand offer
    </Link>
  );

  if (state.status === "loading") {
    return (
      <>
        <PageHeader title="Today" action={newOffer} />
        <Loading label="Loading deals" rows={4} />
      </>
    );
  }
  if (state.status === "error") {
    return (
      <>
        <PageHeader title="Today" action={newOffer} />
        <LoadError message={state.message} onRetry={retry} />
      </>
    );
  }

  const deals = state.data;
  const waiting = deals.filter((d) => needsManager(d.status));
  const open = deals.filter((d) => !needsManager(d.status) && !isClosed(d.status));
  const closed = deals.filter((d) => isClosed(d.status));

  return (
    <>
      <PageHeader title="Today" action={newOffer}>
        {waiting.length === 0
          ? "Nothing needs you right now."
          : waiting.length === 1
            ? "One deal needs you."
            : `${waiting.length} deals need you.`}
      </PageHeader>
      {deals.length === 0 ? (
        <Empty title="No deals yet">
          Add a brand offer to see which creators fit, then open a deal with one of them.
        </Empty>
      ) : (
        <div className="space-y-9">
          <Group title="Needs you" deals={waiting} />
          <Group title="Waiting on others" deals={open} />
          <Group title="Closed" deals={closed} />
        </div>
      )}
    </>
  );
}

function Group({ title, deals }: { title: string; deals: Negotiation[] }) {
  if (deals.length === 0) return null;
  return (
    <section>
      <h2 className="mb-3 text-lg">{title}</h2>
      <ul className="space-y-2.5">
        {deals.map((deal) => (
          <li key={deal.id}>
            <DealRow deal={deal} />
          </li>
        ))}
      </ul>
    </section>
  );
}
