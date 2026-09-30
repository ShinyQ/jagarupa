import {
  type ActionResult,
  createSuccessResult,
  toActionErrorPayload,
} from "@/lib/actions/action-result";

/** Wrap an async handler and always return an ActionResult (never throw to the client). */
export async function withActionResult<T>(
  fn: () => Promise<T>,
): Promise<ActionResult<T>> {
  try {
    return createSuccessResult(await fn());
  } catch (error) {
    return { ok: false, error: toActionErrorPayload(error) };
  }
}
