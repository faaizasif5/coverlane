import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Stop `next dev` from writing its own agent instructions into AGENTS.md.
  agentRules: false,
  experimental: {
    agentUpgrade: false,
    // A certificate of 4 MB, plus what the form adds around it.
    serverActions: { bodySizeLimit: "4.25mb" },
  },
  // `next dev` would otherwise print the arguments of server functions, such as passwords.
  logging: { serverFunctions: false },
  // brand.json lives at the repository root, outside this package.
  turbopack: { root: path.join(import.meta.dirname, "..") },
};

export default nextConfig;
