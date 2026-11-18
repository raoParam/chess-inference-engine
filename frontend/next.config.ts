/** @type {import('next').NextConfig} */
const nextConfig = {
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
