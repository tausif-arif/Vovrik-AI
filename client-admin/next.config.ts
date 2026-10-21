import type { NextConfig } from "next";

/**
 * Backend proxy.
 *
 * The browser talks to same-origin `/v1/*` and Next forwards it, so development has
 * no CORS preflight and the backend URL never reaches the client bundle. The backend
 * additionally checks the `Origin` header against the tenant's allowlist, which means
 * a proxied request carries no Origin and is treated as a non-browser client.
 */
const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/v1/:path*", destination: `${backendUrl}/v1/:path*` }];
  },
  // Allow local network and wildcard tunnels in development
  allowedDevOrigins: [
    "192.168.29.234",
    "localhost:3000",
    "*.ngrok-free.app",
    "*.ngrok.app",
    "*.ngrok.io",
  ],
};

export default nextConfig;
