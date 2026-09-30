"use server";

import { redirect } from "next/navigation";

import { logout } from "./auth.service";

/** Sign out and return to the sign-in page (FR-012). */
export async function signOutAction(): Promise<void> {
  await logout();
  redirect("/login");
}
