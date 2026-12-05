/**
 * Phase 1 design-token SSOT (Taste Skill · software / AI developer tool).
 * App.tsx ConfigProvider and theme-vars.css must stay aligned with these values.
 */

export const FONT_SANS =
  '"IBM Plex Sans", "PingFang SC", "Noto Sans SC", sans-serif';
export const FONT_MONO =
  '"IBM Plex Mono", ui-monospace, "SFMono-Regular", Consolas, monospace';

/** Sharp radius scale for developer tools (Taste `data-radius="sharp"`). */
export const RADIUS = {
  sm: 4,
  md: 6,
  lg: 8,
  xl: 12,
} as const;

/** Spacing scale 4…128 (Taste `--s-1`…`--s-10`). */
export const SPACE = [4, 8, 12, 16, 24, 32, 48, 64, 96, 128] as const;

export const SEMANTIC = {
  light: {
    success: "#0F766E",
    danger: "#DC2626",
    warning: "#D97706",
    info: "#2563EB",
  },
  dark: {
    success: "#2DD4BF",
    danger: "#F87171",
    warning: "#FBBF24",
    info: "#60A5FA",
  },
} as const;

export interface ModeSurfaceTokens {
  /** Page / layout ground */
  bgPage: string;
  /** Primary container / base */
  bgBase: string;
  /** Elevated panels / modal */
  bgElevated: string;
  /** Card surface (slightly above base in dark) */
  bgCard: string;
  /** Secondary / sunken */
  bgSecondary: string;
  /** Tertiary fill */
  bgTertiary: string;
  /** Sidebar */
  bgSidebar: string;
  /** Header */
  bgHeader: string;
  /** Code / toolbar */
  bgCode: string;
  /** Mask overlay */
  bgMask: string;
  /** Spotlight (tooltip chrome) */
  bgSpotlight: string;
  /** Body ink */
  ink: string;
  /** Secondary text */
  inkMuted: string;
  /** Tertiary text */
  inkFaint: string;
  /** Quaternary / disabled-adjacent */
  inkDisabled: string;
  /** Inverse ink (on solid brand) */
  inkInverse: string;
  /** Primary hairline */
  border: string;
  /** Secondary hairline */
  borderSecondary: string;
  /** Strong border / input */
  borderStrong: string;
  /** Fill hover */
  fillHover: string;
  /** Fill secondary */
  fillSecondary: string;
  /** Fill tertiary */
  fillTertiary: string;
  /** Fill quaternary */
  fillQuaternary: string;
  /** Solid CTA background (rose default) */
  btnSolidBg: string;
  /** Solid CTA hover */
  btnSolidBgHover: string;
  /** Solid CTA active */
  btnSolidBgActive: string;
  /** Text on solid CTA */
  btnSolidText: string;
  /** Tab ink / active underline */
  tabInk: string;
  /** Focus ring outline color */
  controlOutline: string;
  /** Ant boxShadow */
  boxShadow: string;
  /** Ant boxShadowSecondary */
  boxShadowSecondary: string;
  /** PWA / browser chrome theme-color */
  themeColor: string;
}

export const SURFACES: { light: ModeSurfaceTokens; dark: ModeSurfaceTokens } = {
  light: {
    bgPage: "#FAFAF9",
    bgBase: "#FFFFFF",
    bgElevated: "#FFFFFF",
    bgCard: "#FFFFFF",
    bgSecondary: "#F5F5F4",
    bgTertiary: "#E7E5E4",
    bgSidebar: "#F5F5F4",
    bgHeader: "#FFFFFF",
    bgCode: "#F5F5F4",
    bgMask: "rgba(28, 25, 23, 0.45)",
    bgSpotlight: "rgba(28, 25, 23, 0.85)",
    ink: "#1C1917",
    inkMuted: "#78716C",
    inkFaint: "#A8A29E",
    inkDisabled: "#D6D3D1",
    inkInverse: "#FFFFFF",
    border: "rgba(28, 25, 23, 0.12)",
    borderSecondary: "rgba(28, 25, 23, 0.08)",
    borderStrong: "rgba(28, 25, 23, 0.18)",
    fillHover: "rgba(28, 25, 23, 0.04)",
    fillSecondary: "rgba(28, 25, 23, 0.06)",
    fillTertiary: "rgba(28, 25, 23, 0.03)",
    fillQuaternary: "rgba(28, 25, 23, 0.02)",
    btnSolidBg: "#1C1917",
    btnSolidBgHover: "#292524",
    btnSolidBgActive: "#1C1917",
    btnSolidText: "#FFFFFF",
    tabInk: "#1C1917",
    controlOutline: "rgba(28, 25, 23, 0.18)",
    boxShadow:
      "0 1px 3px rgba(28, 25, 23, 0.06), 0 1px 2px rgba(28, 25, 23, 0.04)",
    boxShadowSecondary:
      "0 10px 15px -3px rgba(28, 25, 23, 0.08), 0 4px 6px -4px rgba(28, 25, 23, 0.05)",
    themeColor: "#FFFFFF",
  },
  dark: {
    bgPage: "#0C0B0A",
    bgBase: "#161412",
    bgElevated: "#1C1917",
    bgCard: "#1C1917",
    bgSecondary: "#1C1917",
    bgTertiary: "#292524",
    bgSidebar: "#161412",
    bgHeader: "#0C0B0A",
    bgCode: "#1C1917",
    bgMask: "rgba(5, 5, 4, 0.80)",
    bgSpotlight: "rgba(0, 0, 0, 0.85)",
    ink: "#E7E5E4",
    inkMuted: "rgba(231, 229, 228, 0.64)",
    inkFaint: "rgba(231, 229, 228, 0.38)",
    inkDisabled: "rgba(231, 229, 228, 0.22)",
    inkInverse: "#0C0B0A",
    border: "rgba(255, 255, 255, 0.10)",
    borderSecondary: "rgba(255, 255, 255, 0.06)",
    borderStrong: "rgba(255, 255, 255, 0.16)",
    fillHover: "rgba(255, 255, 255, 0.06)",
    fillSecondary: "rgba(255, 255, 255, 0.04)",
    fillTertiary: "rgba(255, 255, 255, 0.03)",
    fillQuaternary: "rgba(255, 255, 255, 0.02)",
    btnSolidBg: "#E8E8ED",
    btnSolidBgHover: "#F3F3F7",
    btnSolidBgActive: "#DEDEE6",
    btnSolidText: "#0A0A0A",
    tabInk: "#FFFFFF",
    controlOutline: "rgba(255, 255, 255, 0.22)",
    boxShadow: "0 4px 6px rgba(0, 0, 0, 0.35)",
    boxShadowSecondary:
      "0 12px 24px -16px rgba(0, 0, 0, 0.35), 0 8px 40px rgba(0, 0, 0, 0.4)",
    themeColor: "#1C1917",
  },
};

/** Ant Design shared radius tokens (explicit SM / default / LG). */
export function antdRadiusTokens() {
  return {
    borderRadiusSM: RADIUS.sm,
    borderRadius: RADIUS.md,
    borderRadiusLG: RADIUS.lg,
  } as const;
}

/** Ant Design surface/text tokens for one mode (rose-neutral base). */
export function antdSurfaceTokens(isDark: boolean) {
  const s = isDark ? SURFACES.dark : SURFACES.light;
  if (!isDark) {
    return {
      colorTextBase: s.ink,
      colorBgBase: s.bgBase,
      boxShadow: s.boxShadow,
      boxShadowSecondary: s.boxShadowSecondary,
      controlOutline: s.controlOutline,
      controlOutlineWidth: 1,
      fontFamily: FONT_SANS,
      fontFamilyCode: FONT_MONO,
      ...antdRadiusTokens(),
    };
  }
  return {
    colorBgBase: s.bgBase,
    colorTextBase: s.ink,
    colorBgContainer: s.bgBase,
    colorBgElevated: s.bgElevated,
    colorBgLayout: s.bgPage,
    colorBgSpotlight: s.bgSpotlight,
    colorBgMask: s.bgMask,
    colorBorder: s.border,
    colorBorderSecondary: s.borderSecondary,
    colorText: s.ink,
    colorTextSecondary: s.inkMuted,
    colorTextTertiary: s.inkFaint,
    colorTextQuaternary: s.inkDisabled,
    colorFill: s.fillHover,
    colorFillSecondary: s.fillSecondary,
    colorFillTertiary: s.fillTertiary,
    colorFillQuaternary: s.fillQuaternary,
    colorBgTextHover: s.fillHover,
    boxShadow: s.boxShadow,
    boxShadowSecondary: s.boxShadowSecondary,
    controlOutline: s.controlOutline,
    controlOutlineWidth: 1,
    fontFamily: FONT_SANS,
    fontFamilyCode: FONT_MONO,
    ...antdRadiusTokens(),
  };
}

/** Rose (default) solid Button / Switch component overrides. */
export function roseSolidComponentTokens(isDark: boolean) {
  const s = isDark ? SURFACES.dark : SURFACES.light;
  return {
    colorPrimary: s.btnSolidBg,
    colorPrimaryHover: s.btnSolidBgHover,
    colorPrimaryActive: s.btnSolidBgActive,
    primaryColor: s.btnSolidText,
    primaryShadow: "none" as const,
  };
}
