import { brandMark, useBranding } from "../../context/branding";
import cx from "classnames";

import { brand } from "../../brand.config";
import {
  OCTOP_EMPTY_MASCOT_SRC,
  resolvePublicAsset,
} from "../../assets/mascot";
import styles from "./EmptyState.module.less";

interface OctopEmptyMascotProps {
  className?: string;
  /** Square edge in px; default 160. */
  size?: number;
}

/**
 * Empty-state mark. When ``brand.assets.mascotEmpty`` is unset, renders a
 * neutral text placeholder so soft white-label installs need no mascot art.
 */
export function OctopEmptyMascot({
  className,
  size = 160,
}: OctopEmptyMascotProps) {
  const customMark = brandMark(useBranding());
  const src =
    customMark ??
    (OCTOP_EMPTY_MASCOT_SRC ? resolvePublicAsset(OCTOP_EMPTY_MASCOT_SRC) : "");

  if (!src) {
    return (
      <div
        className={cx(styles.mascot, className)}
        style={{
          width: size,
          height: size,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: Math.max(12, Math.round(size * 0.12)),
          fontWeight: 600,
          opacity: 0.45,
          letterSpacing: "0.02em",
          userSelect: "none",
        }}
        aria-hidden
      >
        {brand.name}
      </div>
    );
  }

  return (
    <img
      src={src}
      alt=""
      draggable={false}
      className={cx(styles.mascot, className)}
      style={{
        ...(size !== 160 && { width: size, height: size }),
        ...(customMark && { marginTop: 0 }),
      }}
    />
  );
}
