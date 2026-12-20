import type { Metadata } from "next";
import { Matching } from "./matching";

export const metadata: Metadata = { title: "Match creators" };

export default function MatchingPage() {
  return <Matching />;
}
