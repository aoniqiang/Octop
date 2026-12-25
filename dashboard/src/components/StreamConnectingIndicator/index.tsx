import { brandMark, useBranding } from "../../context/branding";
import type { ReactNode } from "react";
import cx from "classnames";
import { brand } from "../../brand.config";
import { MASCOT_TYPE_SRC, resolvePublicAsset } from "../../assets/mascot";
import styles from "./StreamConnectingIndicator.module.less";

interface StreamConnectingIndicatorProps {
  /** Status line under the animation (e.g. 「连接中」). */
  label: ReactNode;
  /** Optional secondary hint. */
  hint?: ReactNode;
  /** Light page chrome vs dark stream surfaces (phone / browser viewport). */
  tone?: "default" | "onDark";
  /** Compact for phone bezel / dock panels. */
  size?: "md" | "sm";
}

/**
 * Shared connecting / waiting-frame indicator for remote browser & desktop.
 * Uses brand mascot when configured; otherwise a text mark.
 */
export default function StreamConnectingIndicator({
  label,
  hint,
  tone = "default",
  size = "md",
}: StreamConnectingIndicatorProps) {
  const customMark = brandMark(useBranding());
  const rootClass = cx(
    styles.root,
    tone === "onDark" && styles.onDark,
    size === "sm" && styles.sizeSm,
  );
  const mascotSrc = MASCOT_TYPE_SRC ? resolvePublicAsset(MASCOT_TYPE_SRC) : "";

  return (
    <div className={rootClass}>
      {mascotSrc || customMark ? (
        <img
          className={styles.mascot}
          src={customMark ?? mascotSrc}
          alt=""
          aria-hidden
          draggable={false}
        />
      ) : (
        <div className={styles.mascot} aria-hidden>
          {brand.name}
        </div>
      )}
      <div className={styles.label}>{label}</div>
      {hint ? <div className={styles.hint}>{hint}</div> : null}
    </div>
  );
}
