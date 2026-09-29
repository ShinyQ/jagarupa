import { HomeDashboard } from "./_components/home-dashboard";

function isEntraConfigured(): boolean {
  return Boolean(
    process.env.ENTRA_TENANT_ID &&
    process.env.ENTRA_CLIENT_ID &&
    process.env.ENTRA_CLIENT_SECRET &&
    process.env.ENTRA_REDIRECT_URI,
  );
}

/** Server wrapper so the Entra flag is read from server env, never shipped as a secret. */
export default function HomePage() {
  return <HomeDashboard entraConfigured={isEntraConfigured()} />;
}
