import { redirect } from "next/navigation";

import { ACCOUNT_SHOP_HREF } from "../account/account-links";

/** Shop settings moved into Account (spec 017 polish): the old URL lands on its Shop section. */
export default function SettingsPage() {
  redirect(ACCOUNT_SHOP_HREF);
}
