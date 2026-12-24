import type { Metadata } from "next";
import Link from "next/link";
import NavigationShell from "@/components/NavigationShell";
import SharedGameViewer from "@/components/SharedGameViewer";
import { decodeShareToken, hydrateShareGame } from "@/lib/shareGame";

interface SharePageProps {
  searchParams: Promise<{ d?: string }>;
}

export async function generateMetadata({ searchParams }: SharePageProps): Promise<Metadata> {
  const { d } = await searchParams;
  const token = typeof d === "string" ? d : "";
  const payload = token ? await decodeShareToken(token) : null;
  const game = payload ? hydrateShareGame(payload) : null;

  if (!game) {
    return {
      title: "Shared Game Review | Chesslysis",
      description: "Open a shared chess game review with move classifications and accuracy.",
    };
  }

  const wName = game.white.name || "White";
  const bName = game.black.name || "Black";
  const wAcc = game.report.white.accuracy !== null ? `${game.report.white.accuracy.toFixed(1)}%` : "—";
  const bAcc = game.report.black.accuracy !== null ? `${game.report.black.accuracy.toFixed(1)}%` : "—";
  const title = `${wName} vs ${bName} — Chesslysis Review`;
  const parts = [`Accuracy ${wAcc} vs ${bAcc}`];
  if (game.featured?.isBrilliant) parts.push(`Brilliant ${game.featured.san}!!`);
  if (game.openingName) parts.push(game.openingName);
  const description = parts.join(" · ");
  const ogUrl = `/api/og/game?d=${encodeURIComponent(token)}`;

  return {
    title,
    description,
    openGraph: {
      title,
      description,
      type: "website",
      images: [
        {
          url: ogUrl,
          width: 1104,
          height: 624,
          alt: `${wName} vs ${bName} game review`,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: [ogUrl],
    },
  };
}

export default async function SharePage({ searchParams }: SharePageProps) {
  const { d } = await searchParams;
  const token = typeof d === "string" ? d : "";
  const payload = token ? await decodeShareToken(token) : null;
  const game = payload ? hydrateShareGame(payload) : null;

  return (
    <NavigationShell>
      {game && token ? (
        <SharedGameViewer token={token} game={game} />
      ) : (
        <div className="mx-auto max-w-md p-8 text-center space-y-4">
          <h1 className="text-xl font-bold text-white">Invalid or expired share link</h1>
          <p className="text-sm text-[#a8a6a2]">
            This game review link could not be decoded. Ask the sender to copy a fresh share link from Chesslysis.
          </p>
          <Link
            href="/"
            className="inline-flex min-h-[44px] items-center justify-center rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-5 text-sm font-extrabold text-[#1d2817] transition-colors"
          >
            Back to Chesslysis
          </Link>
        </div>
      )}
    </NavigationShell>
  );
}
