import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { OctopUser } from "../api/modules/auth";
import { CurrentUserProvider } from "../hooks/useCurrentUser";
import { message } from "../utils/antdMessage";
import RequirePermission from "./RequirePermission";

vi.mock("../utils/antdMessage", () => ({
  message: { warning: vi.fn(), success: vi.fn(), error: vi.fn(), info: vi.fn() },
}));

const setUser = vi.fn();

function renderGuard(pathname: string, user: OctopUser | null) {
  return render(
    <MemoryRouter initialEntries={[pathname]}>
      <CurrentUserProvider user={user} setUser={setUser}>
        <Routes>
          <Route path="/chat" element={<div data-testid="chat-home">chat</div>} />
          <Route
            path="*"
            element={
              <RequirePermission>
                <div data-testid="protected-content">Allowed</div>
              </RequirePermission>
            }
          />
        </Routes>
      </CurrentUserProvider>
    </MemoryRouter>,
  );
}

afterEach(() => {
  setUser.mockClear();
  vi.mocked(message.warning).mockClear();
});

describe("RequirePermission", () => {
  it("用户信息尚未加载时展示加载状态且不渲染受保护内容", () => {
    const { container } = renderGuard("/admin/users", null);
    expect(container.querySelector(".ant-spin")).not.toBeNull();
    expect(screen.queryByTestId("protected-content")).toBeNull();
  });

  it("普通用户缺少路径权限时提示并回到对话", () => {
    const user = {
      id: "u1",
      username: "alice",
      role: "member",
      permissions: ["tasks"],
    } as OctopUser;

    renderGuard("/admin/users", user);
    expect(screen.queryByTestId("protected-content")).toBeNull();
    expect(screen.getByTestId("chat-home")).toBeInTheDocument();
    expect(message.warning).toHaveBeenCalled();
  });

  it("具备对应模块权限或超级管理员角色时正常渲染子内容", () => {
    const permittedUser = {
      id: "u2",
      username: "bob",
      role: "member",
      permissions: ["tasks"],
    } as OctopUser;

    const { unmount } = renderGuard("/tasks", permittedUser);
    expect(screen.getByTestId("protected-content")).toHaveTextContent(
      "Allowed",
    );
    unmount();

    const adminUser = {
      id: "u3",
      username: "root",
      role: "super_admin",
      permissions: [],
    } as OctopUser;

    renderGuard("/admin/users", adminUser);
    expect(screen.getByTestId("protected-content")).toHaveTextContent(
      "Allowed",
    );
    expect(message.warning).not.toHaveBeenCalled();
  });
});
