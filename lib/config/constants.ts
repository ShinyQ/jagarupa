/**
 * Centralized Application Constants
 * Used across both Client and Server environments.
 */

export const APP_CONFIG = {
  name: process.env.NEXT_PUBLIC_APP_NAME || "MII Template Dashboard",
  description: "AI-powered multi-agent template dashboard",
  version: "1.0.0",
} as const;
