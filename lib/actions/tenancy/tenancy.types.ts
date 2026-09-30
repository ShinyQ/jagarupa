/** Hand-written mirrors of specs/001-platform-foundation/contracts/openapi.yaml. */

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

export type ImageEngine = {
  id: string;
  labelKey: string;
  preview: boolean;
  allowed: boolean;
  isDefault: boolean;
};

export type ImageEngineList = { items: ImageEngine[] };

export type IdentityResolveRequest = {
  provider: "entra" | "demo";
  issuer: string;
  subject: string;
  email: string;
  emailVerified: boolean;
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
  engines: ImageEngine[];
  canEdit: boolean;
  demo: boolean;
};
