import type { ReactNode } from "react";
import { createPageMetadata } from "@/lib/seo";

export const metadata = createPageMetadata({
  title: "Free Chess Analysis Board & PGN/FEN Analyzer",
  description:
    "Analyze any chess position, PGN, or FEN live in your browser with Stockfish 19 WASM. Spot blunders, brilliant sacrifices, best moves, and get plain-English AI coaching explanations.",
  path: "/analysis",
  canonical: "/analyse",
  noIndex: true,
});

export default function AnalysisAliasLayout({ children }: { children: ReactNode }) {
  return children;
}
