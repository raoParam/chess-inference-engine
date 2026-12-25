import type { Metadata } from "next";
import Link from "next/link";
import NavigationShell from "@/components/NavigationShell";
import SharedGameViewer from "@/components/SharedGameViewer";
import { getSharedGamesCollection, isMongoConfigured } from "@/lib/mongodb";
import { hydrateShareGame } from "@/lib/shareGame";

interface ShareIdPageProps {
  params: Promise<{ id: string }>;
}

const VALID_ID = /^[A-Za-z0-9_-]{4,24}$/;

async function loadSharedGame(id: string) {
  if (!VALID_ID.test(id) || !isMongoConfigured()) return null;
  try {
    const col = await getSharedGamesCollection();
    const doc = await col.findOne({ _id: id, expiresAt: { $gt: new Date() } });
    if (!doc?.payload) return null;
    return hydrateShareGame(doc.payload);
  } catch (err) {
    if (process.env.NODE_ENV === "development") {
      console.error("[/share/[id]]", err);
    }
    return null;
  }
}

export async function generateMetadata({ params }: ShareIdPageProps): Promise<Metadata> {
  const { id } = await params;
  const game = await loadSharedGame(id);
  const sharePath = `/share/${encodeURIComponent(id)}`;

  if (!game) {
    return {
      title: "Shared Game Expired",
      description: "Shared game links stay active for 3 days.",
      alternates: {
        canonical: sharePath,
      },
      robots: {
        index: false,
        follow: false,
      },
    };
  }

  const wName = game.white.name || "White";
  const bName = game.black.name || "Black";
  const wAcc = game.report.white.accuracy !== null ? `${game.report.white.accuracy.toFixed(1)}%` : "—";
  const bAcc = game.report.black.accuracy !== null ? `${game.report.black.accuracy.toFixed(1)}%` : "—";
  const title = `${wName} vs ${bName} — Game Review`;
  const parts = [`Accuracy ${wAcc} vs ${bAcc}`];
  if (game.featured?.isBrilliant) parts.push(`Brilliant ${game.featured.san}!!`);
  if (game.openingName) parts.push(game.openingName);
  const description = parts.join(" · ");
  const ogUrl = `/api/og/game?id=${encodeURIComponent(id)}`;

  return {
    title,
    description,
    alternates: {
      canonical: sharePath,
    },
    openGraph: {
      title: `${title} | Chesslysis`,
      description,
      url: sharePath,
      siteName: "Chesslysis",
      type: "website",
      images: [
        {
          url: ogUrl,
          width: 1104,
          height: 624,
          alt: `${wName} vs ${bName} chess game review summary card`,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: `${title} | Chesslysis`,
      description,
      images: [ogUrl],
    },
  };
}

export default async function ShareIdPage({ params }: ShareIdPageProps) {
  const { id } = await params;
  const game = await loadSharedGame(id);

  return (
    <NavigationShell>
      {game ? (
        <SharedGameViewer shareId={id} game={game} />
      ) : (
        <div className="mx-auto max-w-md p-8 text-center space-y-4">
          <h1 className="text-xl font-bold text-white">Share link expired or not found</h1>
          <p className="text-sm text-[#a8a6a2]">
            Shared game reviews are automatically removed after 3 days. Ask the sender to share a new link from Chesslysis.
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
