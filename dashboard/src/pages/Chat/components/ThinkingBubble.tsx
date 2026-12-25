import { brandMark, useBranding } from "../../../context/branding";
import { useTranslation } from "react-i18next";
import { brand } from "../../../brand.config";
import { MASCOT_TYPE_SRC, resolvePublicAsset } from "../../../assets/mascot";
import { useElapsedSince } from "../../../hooks/useElapsedSeconds";
import styles from "../index.module.less";

interface ThinkingBubbleProps {
  onCancel?: () => void;
  startedAt: number;
}

export default function ThinkingBubble({
  onCancel,
  startedAt,
}: ThinkingBubbleProps) {
  const customMark = brandMark(useBranding());
  const { t } = useTranslation();
  const typingSrc = MASCOT_TYPE_SRC ? resolvePublicAsset(MASCOT_TYPE_SRC) : "";
  const elapsed = useElapsedSince(startedAt);

  return (
    <div className={styles.thinkingBubble}>
      <div className={styles.avatarCol}>
        <div className={styles.botAvatar}>
          {typingSrc || customMark ? (
            <img
              src={customMark ?? typingSrc}
              alt=""
              aria-hidden
              draggable={false}
            />
          ) : (
            <span aria-hidden>{brand.name.slice(0, 1)}</span>
          )}
        </div>
      </div>
      <div className={styles.thinkingContent}>
        <span className={styles.thinkingDot} />
        <span className={styles.thinkingDot} />
        <span className={styles.thinkingDot} />
        <span className={styles.thinkingText}>
          {t("chat.thinking")}
          {` · ${elapsed}s`}
        </span>
        {onCancel && (
          <button
            className={styles.thinkingCancelBtn}
            onClick={onCancel}
            type="button"
            title={t("common.cancel")}
          >
            {t("common.cancel")}
          </button>
        )}
      </div>
    </div>
  );
}
