"use client";

import { ChartNoAxesColumn, Inbox, Sun, Users } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { usingSampleData } from "@/lib/api";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/dashboard", label: "Today", icon: Sun },
  { href: "/matching", label: "Match creators", icon: Users },
  { href: "/inbox", label: "Inbox", icon: Inbox },
  { href: "/analytics", label: "Insights", icon: ChartNoAxesColumn },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[13.5rem_1fr]">
      <a
        href="#main"
        className="sr-only z-50 rounded-lg bg-card px-3 py-2 focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      <aside className="bg-plum text-white md:sticky md:top-0 md:flex md:h-dvh md:flex-col md:px-3 md:py-6">
        <Link
          href="/dashboard"
          className="hidden px-3 font-heading text-xl font-bold tracking-tight md:block"
        >
          CreatorDeal
        </Link>
        <nav
          aria-label="Main"
          className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-4 bg-plum p-1.5 md:static md:mt-8 md:flex md:flex-col md:gap-1 md:p-0"
        >
          {NAV.map(({ href, label, icon: Icon }) => {
            const active =
              path.startsWith(href) || (href === "/inbox" && path.startsWith("/negotiation"));
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex flex-col items-center gap-1 rounded-xl px-2 py-2 text-center text-xs font-semibold text-white/75 outline-none hover:text-white focus-visible:ring-2 focus-visible:ring-white md:flex-row md:gap-3 md:px-3 md:py-2.5 md:text-sm",
                  active && "bg-plum-soft text-white",
                )}
              >
                <Icon aria-hidden className="size-4.5" />
                {label}
              </Link>
            );
          })}
        </nav>
        <p className="hidden px-3 text-xs leading-relaxed text-white/70 md:mt-auto md:block">
          Every creator and brand here is invented. Nothing is sent to real people.
        </p>
      </aside>
      <div className="min-w-0 pb-20 md:pb-0">
        {usingSampleData && (
          <p className="bg-secondary px-5 py-2 text-center text-xs text-secondary-foreground">
            Sample mode: replies are read by simple rules, not AI, and changes stay in this browser.
          </p>
        )}
        <main id="main" className="mx-auto max-w-6xl px-5 py-7 md:px-9 md:py-9">
          {children}
        </main>
      </div>
    </div>
  );
}
