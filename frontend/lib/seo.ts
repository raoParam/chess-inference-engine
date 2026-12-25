import type { Metadata } from "next";

export const SITE_URL = "https://chesslysis.vercel.app";
export const DEFAULT_OG_IMAGE = "/guide/share-card.png";
export const DEFAULT_OG_ALT =
  "Chesslysis game review share card featuring Réti's brilliant move 9. Qd8+!!";

export interface PageMetadataOptions {
  title: string;
  description: string;
  path: string;
  canonical?: string;
  noIndex?: boolean;
  ogImage?: string;
  ogImageAlt?: string;
}

export function createPageMetadata({
  title,
  description,
  path,
  canonical,
  noIndex = false,
  ogImage = DEFAULT_OG_IMAGE,
  ogImageAlt = DEFAULT_OG_ALT,
}: PageMetadataOptions): Metadata {
  const fullTitle = `${title} | Chesslysis`;
  const canonicalPath = canonical ?? path;

  return {
    title,
    description,
    alternates: {
      canonical: canonicalPath,
    },
    ...(noIndex
      ? {
          robots: {
            index: false,
            follow: false,
          },
        }
      : {}),
    openGraph: {
      type: "website",
      url: canonicalPath,
      siteName: "Chesslysis",
      title: fullTitle,
      description,
      images: [
        {
          url: ogImage,
          width: 880,
          height: 497,
          alt: ogImageAlt,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: fullTitle,
      description,
      images: [ogImage],
    },
  };
}
