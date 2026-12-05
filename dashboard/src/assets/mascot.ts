import { brand } from "../brand.config";

/**
 * Shared empty-state mascot (served from ``dashboard/public``).
 * Paths come from ``brand.config`` — empty string disables the image.
 * Prefer ``OctopEmptyMascot`` / ``EmptyState variant="mascot"`` over hardcoding.
 */
export const OCTOP_EMPTY_MASCOT_SRC = brand.assets.mascotEmpty;

export const MASCOT_PEEK_SRC = brand.assets.mascotPeek;
export const MASCOT_TYPE_SRC = brand.assets.mascotType;

export function resolvePublicAsset(path: string): string {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  const base = import.meta.env.BASE_URL || "/";
  const normalized = path.startsWith("/") ? path.slice(1) : path;
  return `${base}${normalized}`;
}
