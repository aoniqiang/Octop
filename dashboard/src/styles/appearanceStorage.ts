import {
  DEFAULT_CUSTOM_COLOR,
  DEFAULT_PALETTE,
  LEGACY_PALETTE_STORAGE_KEY,
  THEME_STORAGE_KEY,
  VALID_PALETTES,
  normalizeHexColor,
  type ThemePalette,
} from "./themePalettes";

export type ThemePreference = "system" | "light" | "dark";

export type StoredAppearance = {
  preference: ThemePreference;
  palette: ThemePalette;
  /** Brand hex for the "custom" palette; ignored for curated palettes. */
  customColor?: string;
};

const VALID_PREFERENCES: ThemePreference[] = ["system", "light", "dark"];

/**
 * Stamped onto stored theme JSON after the ocean-desk light migration.
 * Absent on older records: those `dark` / `system` values become `light` once.
 * Present afterwards, so a later dark or system choice is left alone.
 */
const OCEAN_DESK_FLAG = 1;

function isPreference(value: unknown): value is ThemePreference {
  return (
    typeof value === "string" && (VALID_PREFERENCES as string[]).includes(value)
  );
}

/** Retired curated keys remapped onto a still-shipped palette. */
const RETIRED_PALETTE_MIGRATIONS: Record<string, ThemePalette> = {
  amber: "slate",
};

function isPalette(value: unknown): value is ThemePalette {
  return (
    typeof value === "string" &&
    ([...VALID_PALETTES, "custom"] as string[]).includes(value)
  );
}

function resolvePalette(value: unknown): ThemePalette | null {
  if (typeof value !== "string") return null;
  if (value in RETIRED_PALETTE_MIGRATIONS) {
    return RETIRED_PALETTE_MIGRATIONS[value];
  }
  if (isPalette(value)) return value;
  return null;
}

function readLegacyPalette(): ThemePalette {
  const stored = localStorage.getItem(LEGACY_PALETTE_STORAGE_KEY);
  return resolvePalette(stored) ?? DEFAULT_PALETTE;
}

function oceanDeskMarked(value: unknown): boolean {
  return (
    typeof value === "object" &&
    value !== null &&
    (value as Record<string, unknown>).oceanDesk === OCEAN_DESK_FLAG
  );
}

/** Unmarked records always resolve to the light desk. Marked ones keep their choice. */
function preferenceForDesk(
  preference: ThemePreference,
  marked: boolean,
): ThemePreference {
  return marked ? preference : "light";
}

function parseStoredAppearance(
  raw: string,
  userId: number | null | undefined,
  fallbackPalette: () => ThemePalette,
): StoredAppearance {
  const fallback = (): StoredAppearance => ({
    preference: "light",
    palette: fallbackPalette(),
    customColor: DEFAULT_CUSTOM_COLOR,
  });

  // Legacy: plain preference string, never marked.
  if (isPreference(raw)) {
    const appearance: StoredAppearance = {
      preference: preferenceForDesk(raw, false),
      palette: fallbackPalette(),
      customColor: DEFAULT_CUSTOM_COLOR,
    };
    if (raw !== "light") writeStoredAppearance(appearance, userId);
    return appearance;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (parsed && typeof parsed === "object") {
      const obj = parsed as Record<string, unknown>;
      const marked = oceanDeskMarked(obj);
      const storedPreference = isPreference(obj.preference)
        ? obj.preference
        : "light";
      const appearance: StoredAppearance = {
        preference: preferenceForDesk(storedPreference, marked),
        palette: resolvePalette(obj.palette) ?? fallbackPalette(),
        customColor:
          normalizeHexColor(obj.customColor as string) ?? DEFAULT_CUSTOM_COLOR,
      };
      if (!marked && storedPreference !== "light") {
        writeStoredAppearance(appearance, userId);
      }
      return appearance;
    }
  } catch {
    // fall through
  }

  return fallback();
}

/**
 * Read light/dark preference + brand palette from the shared `theme` key.
 * Migrates legacy plain-string `theme` and `octop:ui-palette` values.
 * Older unmarked `dark` / `system` preferences become `light` once.
 */
export function readStoredAppearance(userId?: number | null): StoredAppearance {
  if (typeof userId === "number") {
    const own = localStorage.getItem(userAppearanceStorageKey(userId));
    if (!own) return defaultAppearance();
    return parseStoredAppearance(own, userId, () => DEFAULT_PALETTE);
  }
  const raw = localStorage.getItem(THEME_STORAGE_KEY);
  if (!raw) {
    return {
      preference: "light",
      palette: readLegacyPalette(),
      customColor: DEFAULT_CUSTOM_COLOR,
    };
  }
  return parseStoredAppearance(raw, null, readLegacyPalette);
}

export function defaultAppearance(): StoredAppearance {
  return {
    preference: "light",
    palette: DEFAULT_PALETTE,
    customColor: DEFAULT_CUSTOM_COLOR,
  };
}

/** Per-user key so two accounts on one browser do not share a palette. */
export function userAppearanceStorageKey(userId: number): string {
  return `${THEME_STORAGE_KEY}:user:${userId}`;
}

function appearanceStorageKey(userId?: number | null): string {
  return typeof userId === "number"
    ? userAppearanceStorageKey(userId)
    : THEME_STORAGE_KEY;
}

/** Persist both fields. A user id writes that account's key, not the shared boot key. */
export function writeStoredAppearance(
  appearance: StoredAppearance,
  userId?: number | null,
): void {
  localStorage.setItem(
    appearanceStorageKey(userId),
    JSON.stringify({
      preference: appearance.preference,
      palette: appearance.palette,
      customColor:
        normalizeHexColor(appearance.customColor ?? "") ?? DEFAULT_CUSTOM_COLOR,
      oceanDesk: OCEAN_DESK_FLAG,
    }),
  );
  if (typeof userId !== "number") {
    localStorage.removeItem(LEGACY_PALETTE_STORAGE_KEY);
  }
}

/** One-shot boot read + migrate for ThemeProvider initial state. */
export function loadAppearanceOnBoot(): StoredAppearance {
  const appearance = readStoredAppearance();
  writeStoredAppearance(appearance);
  return appearance;
}
