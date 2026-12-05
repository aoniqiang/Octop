/**
 * Soft white-label brand surface.
 * Change display name / assets / external links here — do not rename
 * internal storage keys, DOM ids, antd prefixCls, or X-Octop-* headers.
 */
export const brand = {
  /** User-visible product name */
  name: "【你的品牌名】",
  /** document.title / PWA short name fallback */
  pageTitle: "【你的品牌名】",
  /** <img alt> / aria-label for logos */
  logoAlt: "【你的品牌名】",
  mascotAriaLabel: "【你的品牌名】助手形象",
  copyright: "",

  /** Static assets under dashboard/public (leading /) */
  assets: {
    favicon: "/favico.svg",
    appleTouchIcon: "/apple-touch-icon.png",
    logoMark: "/logo_mark.svg",
    logoHorizontalLight: "/logo_horizontal_dark.png",
    logoHorizontalDark: "/logo_horizontal_white.png",
    /** Empty string → components fall back to text-only empty states */
    mascotEmpty: "",
    mascotPeek: "",
    mascotType: "",
  },

  /**
   * Official / community links. Empty string hides the corresponding UI entry.
   * Soft white-label: leave blank so GitHub / octop.cloud are not exposed.
   */
  links: {
    website: "",
    help: "",
    docs: "",
    github: "",
    download: "",
    /** Memory MCP setup guide (empty = hide docs link / remote installer) */
    memoryDocs: "",
    memoryInstallBase: "",
    channelHelp: "",
  },

  exports: {
    recoveryCodes: "recovery-codes.txt",
    phoneScreenshotPrefix: "phone",
  },

  /** Prefix for browser console diagnostics */
  consoleTag: "[App]",
} as const;

export type BrandConfig = typeof brand;
