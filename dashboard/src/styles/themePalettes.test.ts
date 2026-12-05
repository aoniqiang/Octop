import { describe, expect, it } from "vitest";
import {
  ANTD_BRAND_TOKENS,
  PALETTE_SWATCH,
  VALID_PALETTES,
  brandPrimary,
} from "./themePalettes";
import { RADIUS, antdRadiusTokens } from "./designTokens";

function relativeLuminance(hex: string): number {
  const channels = [1, 3, 5].map((offset) => {
    const value = Number.parseInt(hex.slice(offset, offset + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });

  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

function contrastRatio(foreground: string, background: string): number {
  const foregroundLuminance = relativeLuminance(foreground);
  const backgroundLuminance = relativeLuminance(background);
  const lighter = Math.max(foregroundLuminance, backgroundLuminance);
  const darker = Math.min(foregroundLuminance, backgroundLuminance);
  return (lighter + 0.05) / (darker + 0.05);
}

describe("theme palettes", () => {
  it("exposes the curated palette set", () => {
    expect(VALID_PALETTES).toEqual([
      "rose",
      "crimson",
      "tech",
      "indigo",
      "teal",
      "violet",
      "emerald",
      "slate",
    ]);
  });

  it("uses warm near-black / white monochrome default brand tokens", () => {
    expect(ANTD_BRAND_TOKENS.rose.light.colorPrimary).toBe("#1C1917");
    expect(ANTD_BRAND_TOKENS.rose.light.colorPrimaryHover).toBe("#292524");
    expect(ANTD_BRAND_TOKENS.rose.light.colorPrimaryActive).toBe("#1C1917");
    expect(ANTD_BRAND_TOKENS.rose.light.colorPrimaryBg).toBe(
      "rgba(28, 25, 23, 0.06)",
    );
    expect(ANTD_BRAND_TOKENS.rose.light.colorPrimaryBorder).toBe(
      "rgba(28, 25, 23, 0.15)",
    );
    expect(ANTD_BRAND_TOKENS.rose.dark.colorPrimary).toBe("#FFFFFF");
    expect(ANTD_BRAND_TOKENS.rose.dark.colorLink).toBe("#FFFFFF");
  });

  it("remaps violet and indigo keys onto blue hues (Taste: no violet)", () => {
    expect(ANTD_BRAND_TOKENS.indigo.light.colorPrimary).toBe("#1D4ED8");
    expect(ANTD_BRAND_TOKENS.violet.light.colorPrimary).toBe("#1E40AF");
    expect(PALETTE_SWATCH.indigo.toLowerCase()).toBe("#3b82f6");
    expect(PALETTE_SWATCH.violet.toLowerCase()).toBe("#2563eb");
  });

  it("exposes sharp Ant Design radius tokens", () => {
    expect(antdRadiusTokens()).toEqual({
      borderRadiusSM: 4,
      borderRadius: 6,
      borderRadiusLG: 8,
    });
    expect(RADIUS).toEqual({ sm: 4, md: 6, lg: 8, xl: 12 });
  });

  it.each(
    VALID_PALETTES.filter(
      (palette) => palette !== "rose" && palette !== "crimson",
    ),
  )("keeps %s solid Ant Design states readable with white text", (palette) => {
    for (const mode of ["light", "dark"] as const) {
      const tokens = ANTD_BRAND_TOKENS[palette][mode];
      for (const color of [
        tokens.colorPrimary,
        tokens.colorPrimaryHover,
        tokens.colorPrimaryActive,
      ]) {
        expect(contrastRatio(color, "#FFFFFF")).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it.each(VALID_PALETTES)(
    "uses the brighter %s link color for dark charts",
    (palette) => {
      expect(brandPrimary(palette, true)).toBe(
        ANTD_BRAND_TOKENS[palette].dark.colorLink,
      );
    },
  );
});
