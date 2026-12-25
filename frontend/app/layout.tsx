import { Geist, Geist_Mono } from "next/font/google";
import { ChessComProvider } from "@/lib/ChessComContext";
import { ChessThemeProvider } from "@/lib/ChessThemeContext";
import PwaRegister from "@/components/PwaRegister";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata = {
  metadataBase: new URL("https://chesslysis.vercel.app"),
  title: {
    default: "Chesslysis — Free AI Chess Game Review & Analysis",
    template: "%s | Chesslysis",
  },
  description:
    "Analyze your Chess.com games with Stockfish 19 WASM, detect brilliant sacrifices, play bots, solve daily puzzles, and get human-readable AI coaching explanations — free on web and Android.",
  keywords: [
    "Chesslysis",
    "chess analysis",
    "free chess game review",
    "brilliant move detector",
    "AI chess coach",
    "Stockfish 19 online",
    "Chess.com game analyzer",
    "chess blunder checker",
    "play chess bots",
    "daily chess puzzles",
  ],
  applicationName: "Chesslysis",
  alternates: {
    canonical: "/",
  },
  verification: {
    google: [
      "y-qre8VBxHGQYyCrrTFjdAImhYRQOqHWO5-vBTR-acQ",
      "IvbMc3Lv2Z3GI0rBeYo0r0Lu3NEBjOPpHG7GZMTicsY",
    ],
  },
  robots: {
    index: true,
    follow: true,
  },
  openGraph: {
    type: "website",
    url: "https://chesslysis.vercel.app",
    siteName: "Chesslysis",
    title: "Chesslysis — Free AI Chess Game Review & Analysis",
    description:
      "Stockfish 19 WASM game review, brilliant move detection, plain-English AI coaching, bots, daily puzzles, and shareable review cards.",
    images: [
      {
        url: "/guide/share-card.png",
        width: 880,
        height: 497,
        alt: "Chesslysis game review share card featuring Réti's brilliant move 9. Qd8+!!",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Chesslysis — Free AI Chess Game Review & Analysis",
    description:
      "Analyze Chess.com games free with Stockfish 19 WASM, brilliant move detection, and plain-English AI coaching.",
    images: ["/guide/share-card.png"],
  },
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "Chesslysis",
  },
  icons: {
    icon: [
      { url: "/fevicon.png", type: "image/png" },
      { url: "/icon.png", type: "image/png" },
    ],
    shortcut: "/fevicon.png",
    apple: "/fevicon.png",
  },
};

const jsonLd = {
  "@context": "https://schema.org",
  "@type": "WebApplication",
  name: "Chesslysis",
  url: "https://chesslysis.vercel.app",
  applicationCategory: "GameApplication",
  operatingSystem: "Web, Android",
  description:
    "Free AI chess game review and analysis platform powered by client-side Stockfish 19 WASM with brilliant move detection, bots, daily puzzles, and coaching explanations.",
  offers: {
    "@type": "Offer",
    price: "0",
    priceCurrency: "USD",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased dark`}
    >
      <body className="min-h-full flex flex-col bg-[#161512] text-[#e0deda] selection:bg-[#81b64c] selection:text-white">
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
        />
        <PwaRegister />
        <ChessThemeProvider><ChessComProvider>{children}</ChessComProvider></ChessThemeProvider>
      </body>
    </html>
  );
}
