import type { ReactNode } from "react";
import { createPageMetadata } from "@/lib/seo";

export const metadata = createPageMetadata({
  title: "Profile, Chess.com Sync & Engine Settings",
  description:
    "Connect your public Chess.com username without a password, customize your board theme and Stockfish settings, and track your daily chess learning streak.",
  path: "/profile",
});

export default function ProfileLayout({ children }: { children: ReactNode }) {
  return children;
}
