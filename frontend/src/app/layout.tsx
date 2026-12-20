import type { Metadata } from "next";
import { Gabarito, Nunito_Sans } from "next/font/google";
import { AppShell } from "@/components/app-shell";
import "./globals.css";

const display = Gabarito({ variable: "--font-display", subsets: ["latin"] });
const body = Nunito_Sans({ variable: "--font-body", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "CreatorDeal AI", template: "%s · CreatorDeal AI" },
  description: "Match brand offers to creators, read their replies and agree terms both sides want.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} h-full antialiased`}>
      <body className="min-h-full">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
