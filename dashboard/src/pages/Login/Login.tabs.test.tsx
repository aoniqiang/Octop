import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const oauthStatus = vi.hoisted(() => ({
  providers: [] as { kind: string; display_name: string; enabled: boolean }[],
}));

vi.mock("../../context/ThemeContext", () => ({
  useTheme: () => ({ isDark: false }),
}));

vi.mock("../../api/modules/auth", () => ({
  authApi: {
    getAuthStatus: () => Promise.resolve({ setup_required: false }),
    getOauthStatus: () => Promise.resolve({ providers: oauthStatus.providers }),
    getCaptcha: () => Promise.resolve({ provider: "slider" }),
    getLdapStatus: () => Promise.resolve({ enabled: false, display_name: "" }),
    getPasskeyLoginStatus: () => Promise.resolve({ passwordless_login: false }),
  },
}));

vi.mock("../../utils/locale", () => ({
  applyGuestLocale: () => Promise.resolve(),
  applyUserLocale: () => Promise.resolve(),
}));

import LoginPage from "./index";

function renderLogin() {
  return render(
    <MemoryRouter>
      <LoginPage />
    </MemoryRouter>,
  );
}

describe("Login SSO tabs", () => {
  beforeEach(() => {
    oauthStatus.providers = [];
  });

  it("opens on the SSO tab", async () => {
    renderLogin();

    expect(
      await screen.findByRole("button", { name: "使用 SSO 登录" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "SSO 登录" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "账号登录" })).toHaveAttribute(
      "aria-selected",
      "false",
    );
    expect(
      screen.queryByPlaceholderText(
        /login\.username|用户名或邮箱|username or email/i,
      ),
    ).not.toBeInTheDocument();
  });

  it("switches to the password form", async () => {
    const user = userEvent.setup();
    renderLogin();

    await screen.findByRole("button", { name: "使用 SSO 登录" });
    await user.click(screen.getByRole("tab", { name: "账号登录" }));

    expect(
      screen.getByPlaceholderText(
        /login\.username|用户名或邮箱|username or email/i,
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "使用 SSO 登录" }),
    ).not.toBeInTheDocument();
  });

  it("lists enabled SSO providers on the SSO tab", async () => {
    oauthStatus.providers = [
      { kind: "oidc", display_name: "League", enabled: true },
    ];
    renderLogin();

    expect(
      await screen.findByRole("button", { name: "login.oidcWith" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "使用 SSO 登录" }),
    ).not.toBeInTheDocument();
  });
});
