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
  title: "Chesslysis | Chess Game Review & Analysis",
  description: "AI Chess Analysis and Coach providing human-readable explanations",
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
        <PwaRegister />
        <ChessThemeProvider><ChessComProvider>{children}</ChessComProvider></ChessThemeProvider>
      </body>
    </html>
  );
}
