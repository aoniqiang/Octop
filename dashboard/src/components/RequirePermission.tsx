import { useEffect } from "react";
import { Spin } from "antd";
import { useLocation, useNavigate } from "react-router-dom";
import { useViewUser } from "../context/RoleContext";
import { canAccessPath } from "../utils/permissions";
import { redirectToChatIfForbidden } from "../utils/redirectToChatIfForbidden";

interface Props {
  children: React.ReactNode;
}

/**
 * Wraps routes that have a module permission (or super-admin paths).
 * Shows a spinner while /auth/me is loading. A forbidden path gets a light
 * toast and is replaced with /chat.
 */
export default function RequirePermission({ children }: Props) {
  const user = useViewUser();
  const location = useLocation();
  const navigate = useNavigate();
  const allowed = user !== null && canAccessPath(user, location.pathname);

  useEffect(() => {
    if (!user) return;
    redirectToChatIfForbidden(navigate, user, location.pathname);
  }, [user, location.pathname, navigate]);

  if (user === null) {
    return (
      <div
        style={{
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <Spin size="large" />
      </div>
    );
  }

  if (!allowed) return null;

  return <>{children}</>;
}
