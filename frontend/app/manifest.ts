import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Chesslysis — AI Chess Analysis",
    short_name: "Chesslysis",
    description: "AI Chess Analysis and Coach providing human-readable explanations",
    start_url: "/",
    display: "standalone",
    background_color: "#16110f",
    theme_color: "#1b1a17",
    orientation: "portrait-primary",
    icons: [
      {
        src: "/icon-maskable.png",
        sizes: "512x512",
        type: "image/png",
        purpose: "maskable",
      },
      {
        src: "/icon.png",
        sizes: "512x512",
        type: "image/png",
        purpose: "any",
      },
      {
        src: "/favicon-192.png",
        sizes: "192x192",
        type: "image/png",
        purpose: "any",
      },
    ],
  };
}
