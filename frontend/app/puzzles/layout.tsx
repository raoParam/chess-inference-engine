import type { ReactNode } from "react";
import { createPageMetadata } from "@/lib/seo";

export const metadata = createPageMetadata({
  title: "Daily Chess Puzzle — Train Tactics Free",
  description:
    "Solve a new daily chess puzzle to sharpen your calculation and tactical pattern recognition. Includes hints, ratings, motif breakdowns, and instant Stockfish analysis.",
  path: "/puzzles",
});

export default function PuzzlesLayout({ children }: { children: ReactNode }) {
  return children;
}
