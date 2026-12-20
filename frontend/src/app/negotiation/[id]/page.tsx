import type { Metadata } from "next";
import { Workspace } from "./workspace";

export const metadata: Metadata = { title: "Deal" };

export default async function NegotiationPage({ params }: PageProps<"/negotiation/[id]">) {
  const { id } = await params;
  return <Workspace id={id} />;
}
