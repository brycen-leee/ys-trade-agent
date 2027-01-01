import { useEffect, type ReactNode } from "react";
import { X } from "lucide-react";

export const LIFECYCLE_DOT: Record<string, string> = {
  "待筛选": "#9aa0a8",
  "已评估-入围": "#3d6bf5",
  "已评估-剔除": "#c2c6cc",
  "已挖联系人": "#5b8def",
  "信待审核": "#f59e0b",
  "联系中": "#2563eb",
  "已回复": "#10b981",
  "报价中": "#f97316",
  "已成交": "#059669",
  "已放弃": "#b8bcc3",
  "暂停": "#8b8f97",
};

const STATUS_TO_LIFECYCLE: Record<string, string> = {
  "已发送": "联系中",
  "跟进1": "联系中",
  "跟进2": "联系中",
  "跟进3": "联系中",
};

export function statusLifecycle(status: string): string {
  return STATUS_TO_LIFECYCLE[status] || status;
}

export function StatusPill({ lifecycle }: { lifecycle: string }) {
  const color = LIFECYCLE_DOT[lifecycle] || "#9aa0a8";
  return (
    <span className="status-pill" title={lifecycle}>
      <i className="dot" style={{ background: color }} />
      {lifecycle}
    </span>
  );
}

/** Back-compat alias used by drawers. */
export const LifecycleChip = StatusPill;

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
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <aside className="side-panel" role="dialog" aria-label="记录详情">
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
  );
}
