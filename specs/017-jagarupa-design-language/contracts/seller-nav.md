# UI Contract: Seller Navigation, Account Menu and Brand Tabs

Normative for US1. Implemented in `lib/nav/seller-menu.ts` and `lib/nav/brand-tabs.ts`; consumed by `components/seller/bottom-nav.tsx`, `components/layout/rail.tsx`, `components/seller/account-menu.tsx`, `components/brand/brand-tabs.tsx` and `e2e/nav.spec.ts`. No route is added, removed or redirected.

## 1. Destinations (`SELLER_MENU`, order fixed)

| # | id | href | Label key (`common.nav.*`) | en | id | Icon (lucide) | Active when pathname is |
|---|---|---|---|---|---|---|---|
| 1 | `home` | `/app` | `home` | Home | Beranda | `House` | exactly `/app` |
| 2 | `library` | `/app/library` | `library` | Library | Pustaka | `Images` | `/app/library`, `/app/library/*`, `/app/campaigns`, `/app/campaigns/*` |
| 3 | `studio` | `/app/studio` | `create` | Create | Buat | `Plus` | `/app/studio`, `/app/studio/*`, `/app/planner`, `/app/planner/*` |
| 4 | `runs` | `/app/runs` | `runs` | History | Riwayat | `History` | `/app/runs`, `/app/runs/*` |
| 5 | `brand` | `/app/brand` | `brand` | Brand | Merek | `Palette` | `/app/brand`, `/app/brand/*`, `/app/health`, `/app/health/*` |

- Bottom bar (below `md`): all five, `studio` rendered as a clay filled control in the center slot; each item at least 44 px; `aria-current="page"` on the active item.
- Rail (from `md`): JagaRupa mark; clay button "Create promo" / "Buat Promo" (`common.nav.studio`) linking to `/app/studio`; then `home`, `library`, `runs`, `brand`; bottom area: command palette trigger, notification bell, account avatar.
- Account routes (`/app/account*`, `/app/settings*`, `/app/rules*`): no destination active; avatar has a selected state; `isAccountRoute(pathname)` returns true.

## 2. Mobile header

Page title (from the active destination label, or the account entry label on account routes, via `sellerTitleKey(pathname)`), demo badge (demo sessions), notification bell, avatar. Hidden from `md`.

## 3. Account menu (`ACCOUNT_MENU`)

| id | Target | Label key (`common.account.*`) | en | id | Visible |
|---|---|---|---|---|---|
| `account` | `/app/account` | `account` | Account | Akun | always |
| `shop` | `/app/settings` | `shopSettings` | Shop settings | Pengaturan toko | always |
| `engines` | `/app/settings/engines` | `engines` | Image engines | Mesin gambar | always |
| `rules` | `/app/rules` | `rules` | Rules we check | Aturan yang dicek | always |
| `audit` | `/app/account/audit` | `audit` | Audit records | Catatan audit | always |
| `language` | toggle en / id | `language` | Language | Bahasa | always |
| `theme` | light / dark / system | `theme` | Theme | Tema | always |
| `ops` | `/ops/health` | `ops` | Ops console | Konsol ops | platform operators only |
| `signOut` | sign out action | `signOut` | Sign out | Keluar | always |

Radix dropdown semantics (`menu`, `menuitem`, `menuitemradio` for language and theme), arrow-key navigation, Escape closes and returns focus to the avatar. The ops shell uses the same menu with `seller` (`/app`, label "Seller app" / "Aplikasi penjual") instead of `ops` when the operator also has a seller tenant.

## 4. Brand tabs (`BRAND_TABS`)

| id | href | Active when | Label key (`brand.tabs.*`) | en | id |
|---|---|---|---|---|---|
| `kit` | `/app/brand` | `/app/brand`, `/app/brand/*` | `kit` | Kit | Kit |
| `health` | `/app/health` | `/app/health`, `/app/health/*` | `health` | Health | Kesehatan |

Rendered by `app/(seller)/app/brand/layout.tsx` and `app/(seller)/app/health/layout.tsx` above page content; Radix tabs semantics as links (`role="tablist"` with `aria-current` on the active link).
