import type { NextConfig } from "next";

// Rewrites are fixed at build time. "backend" is the Compose service name.
const backend = process.env.BACKEND_URL ?? "http://backend:8000";

const config: NextConfig = {
  output: "standalone",
  rewrites: async () => [{ source: "/api/:path*", destination: `${backend}/api/:path*` }],
};

export default config;
