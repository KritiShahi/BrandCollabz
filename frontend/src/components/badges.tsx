import { INTENT_LABEL, STATUS_LABEL, needsManager } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Intent, NegotiationStatus } from "@/types";

const pill = "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-bold whitespace-nowrap";

export function StatusBadge({ status }: { status: NegotiationStatus }) {
  return (
    <span
      className={cn(
        pill,
        needsManager(status)
          ? "bg-coral text-foreground"
          : status === "agreed"
            ? "bg-teal-wash text-teal-ink"
            : "bg-secondary text-secondary-foreground",
      )}
    >
      {STATUS_LABEL[status]}
    </span>
  );
}

export function IntentBadge({ intent }: { intent: Intent }) {
  return (
    <span
      className={cn(
        pill,
        intent === "ACCEPT"
          ? "bg-teal-wash text-teal-ink"
          : intent === "DECLINE"
            ? "bg-coral-wash text-coral-ink"
            : "bg-secondary text-secondary-foreground",
      )}
    >
      {INTENT_LABEL[intent]}
    </span>
  );
}

const TINTS = ["bg-[#e9d7ef]", "bg-[#ffdcd8]", "bg-[#cfeae2]", "bg-[#f6e2c4]", "bg-[#d9def5]"];

export function Avatar({ name, className }: { name: string; className?: string }) {
  const initials = name.split(" ").map((part) => part[0]).slice(0, 2).join("");
  const tint = TINTS[[...name].reduce((sum, c) => sum + c.charCodeAt(0), 0) % TINTS.length];
  return (
    <span
      aria-hidden
      className={cn(
        "grid size-11 shrink-0 place-items-center rounded-full font-heading font-semibold text-plum",
        tint, className,
      )}
    >
      {initials}
    </span>
  );
}
