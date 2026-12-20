import { money } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Negotiation } from "@/types";

type DealFigures = Pick<
  Negotiation,
  "cap" | "opening_fee" | "current_fee" | "ask_fee" | "status"
>;

interface Point {
  key: string;
  label: string;
  value: number;
  side: "above" | "below";
  dot: string;
  text?: string;
}

/**
 * Where the deal stands: our offers above the line, the creator's ask and the
 * brand's cap below it. Anything past the cap is shaded coral.
 */
export function DealLine({ deal, compact = false }: { deal: DealFigures; compact?: boolean }) {
  const { cap, opening_fee, current_fee, ask_fee, status } = deal;
  const agreed = status === "agreed";
  const points: Point[] = [];

  if (opening_fee !== null && opening_fee !== current_fee) {
    points.push({ key: "opening", label: "Opened", value: opening_fee, side: "above", dot: "bg-[#c3a3cd]" });
  }
  if (current_fee !== null) {
    points.push({
      key: "current", label: agreed ? "Agreed" : "Our offer", value: current_fee, side: "above",
      dot: agreed ? "bg-teal" : "bg-primary", text: agreed ? "text-teal-ink" : "text-primary",
    });
  }
  const askShown = ask_fee !== null && !agreed;
  if (askShown) {
    points.push({
      key: "ask", label: "They asked", value: ask_fee, side: "below", dot: "bg-coral",
      text: "text-coral-ink",
    });
  }

  const values = [cap, ...points.map((p) => p.value)];
  const low = Math.min(...values) * 0.85;
  const high = Math.max(...values) * 1.08;
  const at = (value: number) => ((value - low) / (high - low)) * 100;
  const capAt = at(cap);
  // Our offer moves below the line, or left of its dot, when it would cover the cap's label.
  const crowdsCap = (p: Point) => p.key === "current" && Math.abs(at(p.value) - capAt) < 16;
  const summary = [...points.map((p) => `${p.label} ${money(p.value)}`), `Brand's cap ${money(cap)}`].join(", ");

  return (
    <div role="img" aria-label={summary} className={compact ? "py-1.5" : "py-17"}>
      <div className={cn("relative rounded-full bg-secondary", compact ? "h-1.5" : "h-2.5")}>
        <div
          className="absolute inset-y-0 right-0 rounded-r-full bg-[repeating-linear-gradient(-45deg,#ffb9b2_0_4px,#ffe3e0_4px_8px)]"
          style={{ left: `${capAt}%` }}
        />
        <div
          className={cn("absolute w-0.5 bg-plum", compact ? "-top-1 h-3.5" : "-top-2 h-6.5")}
          style={{ left: `${capAt}%` }}
        />
        {!compact && (
          <Label position={capAt} side="above" label="Brand's cap" value={cap} />
        )}
        {points.map((p) => (
          <div key={p.key}>
            <span
              className={cn(
                "absolute top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full ring-card transition-[left] duration-500",
                compact ? "size-3 ring-2" : "size-5 ring-4",
                p.dot,
              )}
              style={{ left: `${at(p.value)}%` }}
            />
            {!compact && (
              <Label
                position={at(p.value)}
                side={crowdsCap(p) && !askShown ? "below" : p.side}
                leftOf={
                  (crowdsCap(p) && askShown) ||
                  (p.key === "opening" && current_fee !== null && Math.abs(at(current_fee) - at(p.value)) < 12)
                }
                label={p.label}
                value={p.value}
                className={p.text}
              />
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

function Label({
  position, side, label, value, className, leftOf,
}: {
  position: number;
  side: "above" | "below";
  label: string;
  value: number;
  className?: string;
  leftOf?: boolean;
}) {
  const shift = leftOf ? "-100%" : position > 88 ? "-85%" : position < 12 ? "-15%" : "-50%";
  return (
    <span
      aria-hidden
      className={cn(
        "absolute text-center text-xs leading-tight whitespace-nowrap text-muted-foreground transition-[left] duration-500",
        side === "above" ? "bottom-full mb-3" : "top-full mt-3",
        className,
      )}
      style={{ left: `${position}%`, transform: `translateX(${shift})` }}
    >
      {label}
      <strong className="tabular block font-heading text-base font-semibold">{money(value)}</strong>
    </span>
  );
}
