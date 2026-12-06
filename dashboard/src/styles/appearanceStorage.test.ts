import { afterEach, describe, expect, it } from "vitest";
import {
  loadAppearanceOnBoot,
  readStoredAppearance,
  userAppearanceStorageKey,
  writeStoredAppearance,
} from "./appearanceStorage";
import {
  DEFAULT_CUSTOM_COLOR,
  DEFAULT_PALETTE,
  LEGACY_PALETTE_STORAGE_KEY,
  THEME_STORAGE_KEY,
} from "./themePalettes";

afterEach(() => {
  localStorage.removeItem(THEME_STORAGE_KEY);
  localStorage.removeItem(LEGACY_PALETTE_STORAGE_KEY);
  localStorage.removeItem(userAppearanceStorageKey(1));
  localStorage.removeItem(userAppearanceStorageKey(2));
  localStorage.removeItem(userAppearanceStorageKey(3));
});

describe("appearanceStorage", () => {
  it("defaults to light preference and rose palette", () => {
    expect(readStoredAppearance().preference).toBe("light");
    expect(readStoredAppearance().palette).toBe(DEFAULT_PALETTE);
  });

  it("migrates legacy plain theme string + palette key onto the light desk", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    localStorage.setItem(LEGACY_PALETTE_STORAGE_KEY, "tech");

    const appearance = readStoredAppearance();
    expect(appearance.preference).toBe("light");
    expect(appearance.palette).toBe("tech");
    expect(JSON.parse(localStorage.getItem(THEME_STORAGE_KEY)!)).toMatchObject({
      preference: "light",
      palette: "tech",
      oceanDesk: 1,
    });
  });

  it("reads unified JSON under the theme key", () => {
    localStorage.setItem(
      THEME_STORAGE_KEY,
      JSON.stringify({ preference: "light", palette: "indigo" }),
    );

    const appearance = readStoredAppearance();
    expect(appearance.preference).toBe("light");
    expect(appearance.palette).toBe("indigo");
  });

  it("reads the custom palette with its brand hex", () => {
    localStorage.setItem(
      THEME_STORAGE_KEY,
      JSON.stringify({
        preference: "light",
        palette: "custom",
        customColor: "#AB5E50",
      }),
    );

    const appearance = readStoredAppearance();
    expect(appearance.palette).toBe("custom");
    expect(appearance.customColor).toBe("#ab5e50");
  });

  it("falls back to the default custom color on invalid hex", () => {
    localStorage.setItem(
      THEME_STORAGE_KEY,
      JSON.stringify({
        preference: "light",
        palette: "custom",
        customColor: "not-a-color",
      }),
    );

    expect(readStoredAppearance().customColor).toBe(DEFAULT_CUSTOM_COLOR);
  });

  it("writes preference and palette as different fields in the same key", () => {
    writeStoredAppearance({ preference: "system", palette: "teal" });
    localStorage.setItem(LEGACY_PALETTE_STORAGE_KEY, "should-be-removed");

    writeStoredAppearance({
      preference: "light",
      palette: "custom",
      customColor: "#00AA55",
    });

    expect(localStorage.getItem(LEGACY_PALETTE_STORAGE_KEY)).toBeNull();
    expect(JSON.parse(localStorage.getItem(THEME_STORAGE_KEY)!)).toEqual({
      preference: "light",
      palette: "custom",
      customColor: "#00aa55",
      oceanDesk: 1,
    });
  });

  it("turns an unmarked dark or system preference into light once", () => {
    localStorage.setItem(
      THEME_STORAGE_KEY,
      JSON.stringify({ preference: "dark", palette: "indigo" }),
    );
    expect(readStoredAppearance().preference).toBe("light");
    expect(readStoredAppearance().palette).toBe("indigo");
    expect(JSON.parse(localStorage.getItem(THEME_STORAGE_KEY)!)).toMatchObject({
      preference: "light",
      palette: "indigo",
      oceanDesk: 1,
    });

    localStorage.setItem(
      THEME_STORAGE_KEY,
      JSON.stringify({ preference: "system", palette: "teal" }),
    );
    expect(readStoredAppearance().preference).toBe("light");
    expect(JSON.parse(localStorage.getItem(THEME_STORAGE_KEY)!).oceanDesk).toBe(
      1,
    );
  });

  it("keeps a dark preference once the ocean desk flag is set", () => {
    localStorage.setItem(
      THEME_STORAGE_KEY,
      JSON.stringify({
        preference: "dark",
        palette: "rose",
        oceanDesk: 1,
      }),
    );

    expect(readStoredAppearance().preference).toBe("dark");
    expect(JSON.parse(localStorage.getItem(THEME_STORAGE_KEY)!).preference).toBe(
      "dark",
    );
  });

  it("migrates an unmarked per-user dark preference without touching another account", () => {
    localStorage.setItem(
      userAppearanceStorageKey(1),
      JSON.stringify({ preference: "dark", palette: "violet" }),
    );
    localStorage.setItem(
      userAppearanceStorageKey(2),
      JSON.stringify({
        preference: "dark",
        palette: "indigo",
        oceanDesk: 1,
      }),
    );

    expect(readStoredAppearance(1)).toMatchObject({
      preference: "light",
      palette: "violet",
    });
    expect(readStoredAppearance(2).preference).toBe("dark");
    expect(
      JSON.parse(localStorage.getItem(userAppearanceStorageKey(1))!).oceanDesk,
    ).toBe(1);
  });

  it("loadAppearanceOnBoot migrates legacy keys into unified JSON", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    localStorage.setItem(LEGACY_PALETTE_STORAGE_KEY, "amber");

    const appearance = loadAppearanceOnBoot();
    expect(appearance.preference).toBe("light");
    expect(appearance.palette).toBe("slate");
    expect(localStorage.getItem(LEGACY_PALETTE_STORAGE_KEY)).toBeNull();
    expect(JSON.parse(localStorage.getItem(THEME_STORAGE_KEY)!)).toEqual({
      preference: "light",
      palette: "slate",
      customColor: DEFAULT_CUSTOM_COLOR.toLowerCase(),
      oceanDesk: 1,
    });
  });

  it("falls back safely on invalid JSON or unknown values", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "{not-json");
    expect(readStoredAppearance().preference).toBe("light");
    expect(readStoredAppearance().palette).toBe(DEFAULT_PALETTE);

    localStorage.setItem(
      THEME_STORAGE_KEY,
      JSON.stringify({ preference: "neon", palette: "pink" }),
    );
    expect(readStoredAppearance().preference).toBe("light");
    expect(readStoredAppearance().palette).toBe(DEFAULT_PALETTE);
  });

  it("keeps each user's palette separate from the shared boot key", () => {
    writeStoredAppearance(
      {
        preference: "dark",
        palette: "violet",
        customColor: DEFAULT_CUSTOM_COLOR,
      },
      1,
    );
    writeStoredAppearance(
      {
        preference: "light",
        palette: "indigo",
        customColor: DEFAULT_CUSTOM_COLOR,
      },
      2,
    );
    localStorage.setItem(
      THEME_STORAGE_KEY,
      JSON.stringify({ preference: "dark", palette: "tech" }),
    );

    expect(readStoredAppearance(1).palette).toBe("violet");
    expect(readStoredAppearance(2).palette).toBe("indigo");
    expect(readStoredAppearance(3).palette).toBe(DEFAULT_PALETTE);
    expect(readStoredAppearance().palette).toBe("tech");
  });
});
