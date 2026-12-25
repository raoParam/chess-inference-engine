import type { ReactNode } from "react";
import { createPageMetadata } from "@/lib/seo";

export const metadata = createPageMetadata({
  title: "Play Chess vs AI Bots Online Free",
  description:
    "Challenge Chesslysis AI chess bots across multiple ratings and time controls — from beginner-friendly practice to tough tactical opponents — with instant post-game Stockfish review.",
  path: "/play",
});

export default function PlayLayout({ children }: { children: ReactNode }) {
  return children;
}
