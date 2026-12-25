import type { ReactNode } from "react";
import { createPageMetadata } from "@/lib/seo";

export const metadata = createPageMetadata({
  title: "Game Review & Move-by-Move Analysis",
  description:
    "Review your chess game move by move with Stockfish 19 WASM evaluations, accuracy scores, brilliant move detection, blunder alerts, and plain-English AI coaching.",
  path: "/analysis",
  canonical: "/analyse",
  noIndex: true,
});

export default function AnalysisReviewAliasLayout({ children }: { children: ReactNode }) {
  return children;
}
