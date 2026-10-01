/**
 * Hand-written mirrors of specs/001-platform-foundation/contracts/openapi.yaml.
 * Image engine types (005) live in lib/types/images.ts.
 */

export type Locale = "id" | "en";
export type Role = "owner";
export type Permission =
  | "runs.start"
  | "runs.cancel"
  | "settings.update"
  | "library.read"
  | "library.write"
  | "brand.read"
  | "brand.write";

export type TenantSettings = {
  imageEngineDefault: string;
  imageEnginesAllowed: string[];
  /** 005 FR-011: "Ganti mesin otomatis", default on. */
  imageAutoFallback: boolean;
  locale: Locale;
};

export type TenantSettingsPatch = Partial<TenantSettings>;

export type Tenant = {
  tenantId: string;
  displayName: string;
  plan: "free" | "demo";
  status: "active" | "suspended";
  demo: boolean;
  settings: TenantSettings;
};

export type MeResponse = {
  userId: string;
  displayName: string;
  email?: string;
  demo: boolean;
  activeTenant: Tenant;
  roles: Role[];
  permissions?: Permission[];
};

export type IdentityResolveRequest = {
  provider: "entra" | "demo";
  issuer: string;
  subject: string;
  email: string;
  emailVerified: boolean;
  displayName: string;
};

/** `POST /api/v1/auth/password` (001 FR-005a); the password is never echoed. */
export type PasswordLoginRequest = {
  email: string;
  password: string;
  clientIp: string | null;
};

export type PasswordLoginResponse = {
  userId: string;
  activeTenantId: string | null;
  email: string;
  displayName: string;
};

export type IdentityResolveResponse = {
  userId: string;
  activeTenantId: string | null;
  provisioned: boolean;
};

/** Seller-surface context resolved once per request. */
export type TenantContext = {
  userId: string;
  displayName: string;
  email: string | null;
  demo: boolean;
  tenant: Tenant;
  roles: Role[];
  permissions: Permission[];
};

export type SettingsData = {
  tenant: Tenant;
  canEdit: boolean;
  demo: boolean;
};
