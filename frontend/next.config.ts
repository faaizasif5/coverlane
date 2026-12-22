import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Stop `next dev` from writing its own agent instructions into AGENTS.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // brand.json lives at the repository root, outside this package.
  turbopack: { root: path.join(import.meta.dirname, "..") },
};

export default nextConfig;
