import type { ReactNode } from "react";
import { X } from "lucide-react";

const LIFECYCLE_CLASS: Record<string, string> = {
  "待筛选": "chip blue",
  "已评估-入围": "chip blue",
  "已评估-剔除": "chip muted",
  "已挖联系人": "chip blue",
  "信待审核": "chip warn",
  "联系中": "chip blue",
  "已回复": "chip ok",
  "报价中": "chip warn",
  "已成交": "chip ok",
  "已放弃": "chip muted",
  "暂停": "chip muted",
};

export function LifecycleChip({ lifecycle }: { lifecycle: string }) {
  return <span className={LIFECYCLE_CLASS[lifecycle] || "chip"}>{lifecycle}</span>;
}

export function Chip({ children, tone }: { children: ReactNode; tone?: "ok" | "blue" | "danger" | "warn" | "muted" }) {
  return <span className={"chip" + (tone ? " " + tone : "")}>{children}</span>;
}

export function Banner({ tone, children }: { tone: "err" | "ok"; children: ReactNode }) {
  return <div className={"banner " + tone}>{children}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}

export function ErrorView({ error }: { error: unknown }) {
  const text = typeof error === "string" ? error : JSON.stringify(error, null, 2);
  return <Banner tone="err">{text}</Banner>;
}

export function DrawerShell({
  title,
  subtitle,
  onClose,
  footer,
  children,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  onClose: () => void;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <>
      <div className="overlay" onClick={onClose} />
      <aside className="drawer">
        <div className="drawer-head">
          <div style={{ minWidth: 0 }}>
            <h2>{title}</h2>
            {subtitle ? <div className="cell-mut">{subtitle}</div> : null}
          </div>
          <button className="close-btn" onClick={onClose} aria-label="关闭">
            <X size={18} />
          </button>
        </div>
        <div className="drawer-body">{children}</div>
        {footer ? <div className="drawer-foot">{footer}</div> : null}
      </aside>
    </>
  );
}
