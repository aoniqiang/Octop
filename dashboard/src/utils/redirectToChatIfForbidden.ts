import type { NavigateFunction } from "react-router-dom";
import i18n from "../i18n";
import { message } from "./antdMessage";
import { canAccessPath, type PermissionHolder } from "./permissions";

let lastNoticeAt = 0;

/**
 * Shared gate for route entry and role-preview switches.
 * ``/chat`` is never forbidden, so a denied page cannot loop.
 * Returns true when the path was refused.
 */
export function redirectToChatIfForbidden(
  navigate: NavigateFunction,
  user: PermissionHolder | null | undefined,
  pathname: string,
): boolean {
  if (canAccessPath(user, pathname)) return false;
  const now = Date.now();
  if (now - lastNoticeAt > 800) {
    lastNoticeAt = now;
    message.warning(i18n.t("rolePreview.forbidden"));
  }
  if (pathname !== "/chat") {
    navigate("/chat", { replace: true });
  }
  return true;
}
