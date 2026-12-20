import { useEffect, useRef, useState } from "react";
import { Button, Result, Spin } from "antd";
import { message } from "@/utils/antdMessage";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { getRememberLoginPreference, setAuthToken } from "../../api";
import { glSsoApi } from "../../api/modules/sso";
import { refreshServerLabels } from "../../i18n";
import { apiErrorMessage } from "../../utils/apiError";
import { applyUserLocale } from "../../utils/locale";
import { safeRedirect } from "./OidcComplete";

/** Landing page after /sso/callback: trade the HttpOnly handoff cookie for a session. */
export default function GlSsoComplete() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const did = useRef(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (did.current) return;
    did.current = true;

    const redirect = new URLSearchParams(window.location.search).get(
      "redirect",
    );
    if (window.location.search) {
      window.history.replaceState(null, "", window.location.pathname);
    }

    void glSsoApi
      .createSession()
      .then(async (res) => {
        setAuthToken(res.access_token, getRememberLoginPreference());
        await applyUserLocale(res.user.locale);
        void refreshServerLabels(res.user.locale);
        navigate(safeRedirect(redirect), { replace: true });
      })
      .catch((err) => {
        const text = apiErrorMessage(err, t("login.glSso.failed"), t);
        setError(text);
        message.error(text);
      });
  }, [navigate, t]);

  if (error) {
    return (
      <Result
        status="error"
        title={t("login.glSso.title")}
        subTitle={error}
        extra={
          <Button
            type="primary"
            onClick={() => navigate("/login", { replace: true })}
          >
            {t("login.glSso.backToLogin")}
          </Button>
        }
      />
    );
  }

  return (
    <div
      style={{
        minHeight: "100dvh",
        boxSizing: "border-box",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding:
          "env(safe-area-inset-top, 0px) env(safe-area-inset-right, 0px) env(safe-area-inset-bottom, 0px) env(safe-area-inset-left, 0px)",
      }}
    >
      <Spin size="large" tip={t("login.glSso.loading")} />
    </div>
  );
}
