import type { ReactNode } from "react";
import { createPageMetadata } from "@/lib/seo";

export const metadata = createPageMetadata({
  title: "Opening Repertoire & Win-Rate Tracker",
  description:
    "Track your most played White and Black chess openings, win rates, and game counts across your Chess.com history and Chesslysis bot matches.",
  path: "/repertoire",
});

export default function RepertoireLayout({ children }: { children: ReactNode }) {
  return children;
}
