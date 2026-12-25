import type { ReactNode } from "react";
import { createPageMetadata } from "@/lib/seo";

export const metadata = createPageMetadata({
  title: "Game History & Past Chess Reviews",
  description:
    "Browse, filter, and revisit all your imported Chess.com games and local bot matches, and launch instant Stockfish 19 WASM game reviews on any match.",
  path: "/history",
});

export default function HistoryLayout({ children }: { children: ReactNode }) {
  return children;
}
