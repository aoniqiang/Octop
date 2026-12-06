import type { ReactNode } from "react";
import { ConfigProvider, theme } from "antd";
import styles from "./LoginOcean.module.less";

const BACKGROUND_VIDEO = "/ocean-shipping-login-bg.mp4";

export default function LoginOcean({ children }: { children: ReactNode }) {
  return (
    <ConfigProvider
      theme={{
        algorithm: theme.defaultAlgorithm,
        token: {
          colorPrimary: "#111827",
          colorBgContainer: "#ffffff",
          colorText: "#0f172a",
          colorTextPlaceholder: "#94a3b8",
          colorBorder: "#e5e7eb",
          borderRadius: 12,
        },
      }}
    >
      <div className={styles.page}>
        <div className={styles.scene} aria-hidden>
          <video
            className={styles.video}
            autoPlay
            muted
            loop
            playsInline
            preload="auto"
          >
            <source src={BACKGROUND_VIDEO} type="video/mp4" />
          </video>
          <div className={styles.veil} />
        </div>
        <div className={styles.frame}>{children}</div>
      </div>
    </ConfigProvider>
  );
}
