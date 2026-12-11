import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { OctopUser } from "../api/modules/auth";
import { useCurrentUser } from "../hooks/useCurrentUser";
import {
  accountTier,
  permissionsForTier,
  type AccountTier,
} from "../utils/permissions";

const STORAGE_KEY = "octop.previewRole";

type RoleContextValue = {
  actualTier: AccountTier | "custom" | null;
  previewRole: AccountTier | null;
  viewUser: OctopUser | null;
  setPreviewRole: (role: AccountTier) => void;
  showSwitcher: boolean;
};

const RoleContext = createContext<RoleContextValue | null>(null);

function readStoredPreview(): AccountTier | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (raw === "super_admin" || raw === "admin" || raw === "member") return raw;
  } catch {
    /* private mode */
  }
  return null;
}

function writeStoredPreview(role: AccountTier): void {
  try {
    sessionStorage.setItem(STORAGE_KEY, role);
  } catch {
    /* private mode */
  }
}

/** Preview cannot rise above the real account, except an admin in local dev. */
export function clampPreviewRole(
  actual: AccountTier | "custom" | null,
  stored: AccountTier | null,
): AccountTier | null {
  if (actual === null || actual === "custom") return null;
  if (actual === "member") return "member";
  if (actual === "admin") {
    if (!import.meta.env.DEV) return "admin";
    return stored ?? "admin";
  }
  return stored ?? "super_admin";
}

export function RoleProvider({ children }: { children: ReactNode }) {
  const user = useCurrentUser();
  const [stored, setStored] = useState<AccountTier | null>(readStoredPreview);
  const actualTier = accountTier(user?.role);

  const previewRole = clampPreviewRole(actualTier, stored);

  const setPreviewRole = useCallback(
    (role: AccountTier) => {
      const next = clampPreviewRole(actualTier, role);
      if (!next) return;
      setStored(next);
      writeStoredPreview(next);
    },
    [actualTier],
  );

  const viewUser = useMemo(() => {
    if (!user || !previewRole || actualTier === "custom") return user;
    return {
      ...user,
      role: previewRole,
      permissions: [...permissionsForTier(previewRole)],
    };
  }, [user, previewRole, actualTier]);

  const showSwitcher =
    actualTier === "super_admin" ||
    (import.meta.env.DEV && actualTier === "admin");

  const value = useMemo(
    () => ({
      actualTier,
      previewRole,
      viewUser,
      setPreviewRole,
      showSwitcher,
    }),
    [actualTier, previewRole, viewUser, setPreviewRole, showSwitcher],
  );

  return <RoleContext.Provider value={value}>{children}</RoleContext.Provider>;
}

/** Permission view. Falls back to the signed-in user outside RoleProvider. */
export function useViewUser(): OctopUser | null {
  const ctx = useContext(RoleContext);
  const current = useCurrentUser();
  if (!ctx) return current;
  return ctx.viewUser;
}

export function useRolePreview(): RoleContextValue {
  const ctx = useContext(RoleContext);
  const current = useCurrentUser();
  if (ctx) return ctx;
  const tier = accountTier(current?.role);
  return {
    actualTier: tier,
    previewRole: tier === "custom" ? null : tier,
    viewUser: current,
    setPreviewRole: () => undefined,
    showSwitcher: false,
  };
}
