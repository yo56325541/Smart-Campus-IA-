import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Image Docker minimale (node server.js) — cf. frontend/Dockerfile
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
