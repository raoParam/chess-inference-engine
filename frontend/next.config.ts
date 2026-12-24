/** @type {import('next').NextConfig} */
const nextConfig = {
  outputFileTracingIncludes: {
    "/api/og/game": [
      "./public/pieces/**/*",
      "./public/avatars/**/*",
      "./public/bots/**/*",
      "./public/icon.png",
    ],
  },
  async redirects() {
    return [
      {
        source: "/analysis",
        destination: "/analyse",
        permanent: true,
      },
      {
        source: "/analysis/:id",
        destination: "/analyse/:id",
        permanent: true,
      },
      {
        source: "/analyze/:id",
        destination: "/analyse/:id",
        permanent: true,
      },
    ];
  },
  async rewrites() {
    return [
      {
        source: "/api/py/:path*",
        destination: `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/:path*`,
      },
    ];
  },
};

export default nextConfig;
