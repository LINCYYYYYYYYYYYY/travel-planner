import type { NextConfig } from "next";

// Rewrites are fixed at build time. "backend" is the Compose service name.
const backend = process.env.BACKEND_URL ?? "http://backend:8000";

const config: NextConfig = {
  output: "standalone",
  // Free map servers can take 40 s; the default proxy cuts requests at 30 s.
  experimental: { proxyTimeout: 90_000 },
  rewrites: async () => [{ source: "/api/:path*", destination: `${backend}/api/:path*` }],
};

export default config;
