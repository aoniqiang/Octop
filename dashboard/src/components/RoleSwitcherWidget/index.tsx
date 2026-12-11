import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { isChatPath } from "../../layouts/chatHistoryRail";
import { useRolePreview } from "../../context/RoleContext";
import {
  permissionsForTier,
  type AccountTier,
  type PermissionHolder,
} from "../../utils/permissions";
import { redirectToChatIfForbidden } from "../../utils/redirectToChatIfForbidden";
import styles from "./RoleSwitcherWidget.module.less";

const TIERS: AccountTier[] = ["super_admin", "admin", "member"];

const LABEL_KEY: Record<AccountTier, string> = {
  super_admin: "rolePreview.superAdmin",
  admin: "rolePreview.admin",
  member: "rolePreview.member",
};

export default function RoleSwitcherWidget() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { previewRole, viewUser, setPreviewRole, showSwitcher } =
    useRolePreview();
  const [open, setOpen] = useState(false);

  if (!showSwitcher || !previewRole || !viewUser) return null;

  const choose = (tier: AccountTier) => {
    setOpen(false);
    if (tier === previewRole) return;
    const next: PermissionHolder = {
      ...viewUser,
      role: tier,
      permissions: [...permissionsForTier(tier)],
    };
    setPreviewRole(tier);
    redirectToChatIfForbidden(navigate, next, pathname);
  };

  return (
    <div className={`${styles.dock} ${isChatPath(pathname) ? styles.dockOnChat : ""}`}>
      {open ? (
        <div className={styles.menu} role="menu">
          {TIERS.map((tier) => (
            <button
              key={tier}
              type="button"
              role="menuitem"
              className={`${styles.option} ${
                tier === previewRole ? styles.optionActive : ""
              }`}
              onClick={() => choose(tier)}
            >
              {t(LABEL_KEY[tier])}
            </button>
          ))}
        </div>
      ) : null}
      <button
        type="button"
        className={styles.capsule}
        aria-expanded={open}
        aria-label={t("rolePreview.switch")}
        onClick={() => setOpen((value) => !value)}
      >
        <span className={styles.dot} />
        {t(LABEL_KEY[previewRole])}
      </button>
    </div>
  );
}
