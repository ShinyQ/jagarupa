export type SessionProvider = "entra" | "demo";

/** Signed `jr_session` cookie payload (research R2). */
export type SessionPayload = {
  v: 1;
  userId: string;
  provider: SessionProvider;
  email: string;
  name: string;
  activeTenantId: string | null;
  demo: boolean;
  /**
   * Platform operator (016, 013 allowlist). Set only at Entra ID sign-in when
   * the user id is in `PLATFORM_OPS_ALLOWLIST`; never for demo sessions.
   */
  /** Platform operator (013 FR-005): set only at Entra ID sign-in from `PLATFORM_OPS_ALLOWLIST`, never for demo. */
  platformOps?: boolean;
  iat: number;
  exp: number;
};

/** Session view exposed to server code. Roles are never stored; read them from `/api/v1/me`. */
export type SessionUser = Omit<SessionPayload, "v" | "iat" | "exp">;
