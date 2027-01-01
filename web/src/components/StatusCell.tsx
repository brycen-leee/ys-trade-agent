import { useEffect, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";
import { api } from "../api";
import type { Card } from "../types";
import { StatusPill } from "./ui";

const STATUS_DOT: Record<string, string> = {
  "待筛选": "#9aa0a8",
  "已评估-入围": "#3d6bf5",
  "已评估-剔除": "#c2c6cc",
  "已挖联系人": "#5b8def",
  "信待审核": "#f59e0b",
  "已发送": "#2563eb",
  "跟进1": "#2563eb",
  "跟进2": "#2563eb",
  "跟进3": "#2563eb",
  "已回复": "#10b981",
  "报价中": "#f97316",
  "已成交": "#059669",
  "已放弃": "#b8bcc3",
  "暂停": "#8b8f97",
};

export function StatusCell({ card, date, onChanged }: { card: Card; date: string; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const targets = card.allowed_targets || [];

  useEffect(() => {
    if (!open) return;
    function onDown(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    window.addEventListener("mousedown", onDown);
    return () => window.removeEventListener("mousedown", onDown);
  }, [open]);

  async function pick(to: string) {
    setOpen(false);
    let reason = "";
    if (to === "暂停" || to === "已放弃") {
      const def = to === "已放弃" ? "无回复" : "客户暂停";
      const v = window.prompt(
        to === "已放弃"
          ? "放弃原因（邮箱失效/无回复/明确拒绝/无认证资质/价格不匹配/同行/其他）"
          : "暂停原因",
        def
      );
      if (v == null) return;
      reason = v.trim();
    }
    try {
      await api.setStatus(card.lead_id, { to, date, reason: reason || undefined });
      onChanged();
    } catch (e: any) {
      window.alert("无法变更状态：" + JSON.stringify(e.payload || String(e)));
    }
  }

  return (
    <span className="status-cell" ref={ref} onClick={(e) => e.stopPropagation()}>
      <button className="status-btn" onClick={() => setOpen((o) => !o)} title="点击变更状态">
        <StatusPill lifecycle={card.lifecycle} />
        <ChevronDown size={12} className="status-caret" />
      </button>
      {open && (
        <div className="status-menu">
          <div className="status-menu-head">变更状态</div>
          {targets.length === 0 && <div className="status-menu-empty">当前状态无可用流转</div>}
          {targets.map((t) => (
            <div
              key={t}
              className={"status-opt" + (t === card.status ? " sel" : "")}
              onClick={(e) => {
                e.stopPropagation();
                pick(t);
              }}
            >
              <span className="status-pill">
                <i className="dot" style={{ background: STATUS_DOT[t] || "#9aa0a8" }} />
                {t}
              </span>
            </div>
          ))}
        </div>
      )}
    </span>
  );
}
