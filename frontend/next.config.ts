import type { NextConfig } from "next";
import path from "node:path";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Do not let Next write agent docs into the project.
  agentRules: false,
  devIndicators: { position: "bottom-right" },
  experimental: { agentUpgrade: false },
  // The app lives in frontend/ inside a larger (Python) repository: pin tracing to this folder.
  outputFileTracingRoot: path.join(import.meta.dirname),
  turbopack: { root: path.join(import.meta.dirname) },
  // The simplified information architecture: old routes keep working and land on their new home.
  async redirects() {
    return [
      { source: "/overview", destination: "/", permanent: false },
      { source: "/taxonomy/skills", destination: "/taxonomy?side=skills", permanent: false },
      { source: "/taxonomy/tasks", destination: "/taxonomy?side=tasks", permanent: false },
      { source: "/explorer", destination: "/insights?tab=semantic", permanent: false },
      { source: "/relationships", destination: "/insights?tab=relationships", permanent: false },
      { source: "/workforce", destination: "/insights?tab=workforce", permanent: false },
      { source: "/seniority", destination: "/insights?tab=workforce&seniority=1", permanent: false },
      { source: "/methodology", destination: "/evaluation#methodology", permanent: false },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};

export default nextConfig;
