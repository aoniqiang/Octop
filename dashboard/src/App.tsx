import { createGlobalStyle } from "antd-style";
import { ConfigProvider, theme as antdTheme } from "antd";
import zhCN from "antd/locale/zh_CN";
import enUS from "antd/locale/en_US";
import dayjs from "dayjs";
import "dayjs/locale/zh-cn";
import { useEffect } from "react";
import {
  DesktopChromeProvider,
  useDesktopChrome,
} from "./hooks/useDesktopChrome";
import { useNativeWindowChrome } from "./hooks/useNativeWindowChrome";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { routerBasename } from "./utils/publicUrl";
import { useTranslation } from "react-i18next";
import MainLayout from "./layouts/MainLayout";
import LoginPage from "./pages/Login";
import OidcComplete from "./pages/Login/OidcComplete";
import SetupPage from "./pages/Setup";
import InvitePage from "./pages/Invite";
import SharePage from "./pages/Share";
import AuthGuard from "./components/AuthGuard";
import PwaUpdatePrompt from "./components/PwaUpdatePrompt";
import DesktopWindowDragBand from "./components/DesktopWindowDragBand";
import WindowsAppMenu from "./components/WindowsAppMenu";
import OctopSpinner from "./components/OctopSpinner";
import { AntdAppProvider } from "./components/AntdAppProvider";
import { popupLayer } from "./utils/overlayLayers";
import GlobalErrorBoundary from "./components/ErrorBoundary";
import { ThemeProvider, useTheme } from "./context/ThemeContext";
import { AgentProvider } from "./context/AgentContext";
import { LayoutModeProvider } from "./context/LayoutModeContext";
import { VoiceOutputProvider } from "./context/VoiceOutputContext";
import { useIsMobile } from "./hooks/useIsMobile";
import { useUnauthorizedRedirect } from "./hooks/useUnauthorizedRedirect";
import { brand } from "./brand.config";
import {
  SURFACES,
  antdSurfaceTokens,
  roseSolidComponentTokens,
} from "./styles/designTokens";
import { brandTokensFor } from "./styles/themePalettes";
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./styles/theme-vars.css";
import "./styles/layout.css";
import "./styles/form-override.css";
import "./styles/spin-override.css";

const GlobalStyle = createGlobalStyle`
* {
  margin: 0;
  box-sizing: border-box;
}
html, body {
  font-family: var(--fn-font-sans, "IBM Plex Sans", "PingFang SC", "Noto Sans SC", sans-serif);
}
code, kbd, pre, samp {
  font-family: var(--fn-font-mono, "IBM Plex Mono", ui-monospace, monospace);
}
`;

function ThemedApp() {
  const { isDark, palette, customColor } = useTheme();
  const { t, i18n } = useTranslation();
  const isMobile = useIsMobile();
  const desktopChrome = useDesktopChrome();
  // Native window buttons follow the app theme. Linux draws square ones.
  useNativeWindowChrome();
  const brandTokens = brandTokensFor(palette, isDark, customColor);
  // Make antd built-ins (Popconfirm OK/Cancel, Modal default footer, Empty,
  // Pagination, DatePicker, Table… ) follow the current UI language.
  // DatePicker month/weekday labels come from dayjs — keep it in sync too.
  const isZh = i18n.language?.toLowerCase().startsWith("zh") ?? false;
  const antdLocale = isZh ? zhCN : enUS;
  dayjs.locale(isZh ? "zh-cn" : "en");

  useUnauthorizedRedirect();

  // Set document title based on current language
  useEffect(() => {
    document.title = t("app.pageTitle", brand.pageTitle);
  }, [t]);

  const surface = isDark ? SURFACES.dark : SURFACES.light;
  // Near-ink primary derives a heavy controlOutline; keep a thin soft ring.
  const focusRing = `0 0 0 1px ${surface.controlOutline}`;
  // Rose keeps mono solid CTAs; colored palettes follow brand (Taste: one accent).
  const solidButton =
    palette === "rose"
      ? roseSolidComponentTokens(isDark)
      : {
          colorPrimary: brandTokens.colorPrimary,
          colorPrimaryHover: brandTokens.colorPrimaryHover,
          colorPrimaryActive: brandTokens.colorPrimaryActive,
          primaryShadow: "none" as const,
        };

  const themeConfig = {
    algorithm: isDark ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
    token: {
      ...antdSurfaceTokens(isDark),
      ...brandTokens,
      ...(isMobile
        ? {
            fontSize: 15,
            fontSizeSM: 13,
            fontSizeLG: 17,
            fontSizeXL: 22,
            controlHeight: 36,
          }
        : {}),
    },
    components: isDark
      ? {
          Modal: {
            headerBg: "var(--fn-bg-modal)",
            contentBg: "var(--fn-bg-modal)",
          },
          Input: { colorBgBase: surface.bgBase, activeShadow: focusRing },
          InputNumber: { colorBgBase: surface.bgBase, activeShadow: focusRing },
          Select: {
            colorBgBase: surface.bgBase,
            selectorBg: surface.bgBase,
            activeOutlineColor: surface.controlOutline,
          },
          DatePicker: { colorBgBase: surface.bgBase, activeShadow: focusRing },
          Segmented: { itemSelectedBg: surface.bgElevated },
          Card: { colorBgContainer: surface.bgCard },
          Tooltip: { colorBgSpotlight: surface.bgTertiary },
          Button: solidButton,
          Switch: {
            colorPrimary: solidButton.colorPrimary,
            colorPrimaryHover: solidButton.colorPrimaryHover,
            /* Rose uses soft-white track + dark handle; colored tracks keep a white handle. */
            handleBg: palette === "rose" ? surface.btnSolidText : "#ffffff",
          },
          Tabs: {
            itemColor: "rgba(255, 255, 255, 0.7)",
            itemSelectedColor: "rgba(255, 255, 255, 0.9)",
            itemHoverColor: "rgba(255, 255, 255, 0.9)",
            itemActiveColor: "rgba(255, 255, 255, 0.9)",
            inkBarColor: surface.tabInk,
          },
        }
      : {
          Input: { activeShadow: focusRing },
          InputNumber: { activeShadow: focusRing },
          Select: { activeOutlineColor: surface.controlOutline },
          DatePicker: { activeShadow: focusRing },
          Button: solidButton,
          Switch: {
            colorPrimary: solidButton.colorPrimary,
            colorPrimaryHover: solidButton.colorPrimaryHover,
          },
          Tabs: {
            itemColor: "rgba(28, 25, 23, 0.7)",
            itemSelectedColor: "rgba(28, 25, 23, 0.9)",
            itemHoverColor: "rgba(28, 25, 23, 0.9)",
            itemActiveColor: "rgba(28, 25, 23, 0.9)",
            inkBarColor: surface.tabInk,
          },
        },
  };

  return (
    <ConfigProvider
      theme={themeConfig}
      prefixCls="octop"
      locale={antdLocale}
      getPopupContainer={popupLayer}
      spin={{ indicator: <OctopSpinner /> }}
    >
      <AntdAppProvider>
        <DesktopChromeProvider value={desktopChrome}>
          <PwaUpdatePrompt />
          {/* Login, setup and invite sit outside MainLayout, so the drag
              strip has to live above the router, not only inside the shell. */}
          <DesktopWindowDragBand />
          <WindowsAppMenu />
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/login/oidc/complete" element={<OidcComplete />} />
            <Route path="/setup" element={<SetupPage />} />
            <Route path="/invite" element={<InvitePage />} />
            <Route path="/share/:shareId" element={<SharePage />} />
            <Route
              path="/*"
              element={
                <AuthGuard>
                  <AgentProvider>
                    <LayoutModeProvider>
                      <VoiceOutputProvider>
                        <MainLayout />
                      </VoiceOutputProvider>
                    </LayoutModeProvider>
                  </AgentProvider>
                </AuthGuard>
              }
            />
          </Routes>
        </DesktopChromeProvider>
      </AntdAppProvider>
    </ConfigProvider>
  );
}

function App() {
  return (
    // `useTransitions` off: with router transitions on, React keeps the old
    // page mounted while a lazy route chunk downloads and never renders the
    // Suspense fallback, so a nav click looks like it did nothing.
    <BrowserRouter basename={routerBasename()} useTransitions={false}>
      <GlobalErrorBoundary>
        <GlobalStyle />
        <ThemeProvider>
          <ThemedApp />
        </ThemeProvider>
      </GlobalErrorBoundary>
    </BrowserRouter>
  );
}

export default App;
