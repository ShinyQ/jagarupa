/**
 * Shared action infrastructure. Domain actions live in vertical slices:
 * `lib/actions/{auth,tenancy,runs,credits,preferences,library}/`.
 */
export {
  type ActionErrorCode,
  type ActionErrorPayload,
  type ActionResult,
  ActionError,
  createErrorResult,
  createSuccessResult,
  isActionError,
  toActionErrorPayload,
} from "./action-result";

export { withActionResult } from "./middleware.actions";
