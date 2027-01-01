import { useState } from "react";
import { api } from "../api";
import type { Card } from "../types";
import { Chip, LIFECYCLE_DOT, statusLifecycle } from "./ui";

const BOARD_COLUMNS = ["待筛选", "已评估-入围", "已挖联系人", "信待审核", "联系中", "已回复", "报价中", "已成交", "已放弃", "暂停"];

export function BoardView({
  cards,
  date,
  onOpen,
  onChanged,
}: {
  cards: Card[];
  date: string;
  onOpen: (id: string) => void;
  onChanged: () => void;
}) {
  const [dragId, setDragId] = useState<string | null>(null);
  const [overCol, setOverCol] = useState<string | null>(null);

  const groups = new Map<string, Card[]>();
  cards.forEach((c) => {
    const arr = groups.get(c.lifecycle) || [];
    arr.push(c);
    groups.set(c.lifecycle, arr);
  });
  const cols = BOARD_COLUMNS.filter((l) => (groups.get(l) || []).length > 0);

  async function drop(target: string) {
    setOverCol(null);
    const card = cards.find((c) => c.lead_id === dragId);
    setDragId(null);
    if (!card || card.lifecycle === target) return;
    const allowed = (card.allowed_targets || []).find((t) => statusLifecycle(t) === target);
    if (!allowed) {
      window.alert(
        `无法把「${card.status}」拖到「${target}」。\n当前可用流转：${(card.allowed_targets || []).join(" / ") || "无"}`
      );
      return;
    }
    let reason = "";
    if (allowed === "暂停" || allowed === "已放弃") {
      const def = allowed === "已放弃" ? "无回复" : "客户暂停";
      const v = window.prompt(
        allowed === "已放弃"
          ? "放弃原因（邮箱失效/无回复/明确拒绝/无认证资质/价格不匹配/同行/其他）"
          : "暂停原因",
        def
      );
      if (v == null) return;
      reason = v.trim();
    }
    try {
      await api.setStatus(card.lead_id, { to: allowed, date, reason: reason || undefined });
      onChanged();
    } catch (e: any) {
      window.alert("变更失败：" + JSON.stringify(e.payload || String(e)));
    }
  }

  if (cols.length === 0) {
    return (
      <div className="empty">
        <b>没有可展示的线索</b>
        调整筛选条件试试。
      </div>
    );
  }

  return (
    <div className="board">
      {cols.map((lc) => (
        <div
          key={lc}
          className={"board-col" + (overCol === lc ? " over" : "")}
          onDragOver={(e) => {
            e.preventDefault();
            setOverCol(lc);
          }}
          onDragLeave={() => setOverCol((v) => (v === lc ? null : v))}
          onDrop={(e) => {
            e.preventDefault();
            drop(lc);
          }}
        >
          <div className="board-col-head">
            <span className="dot" style={{ background: LIFECYCLE_DOT[lc] || "#9aa0a8" }} />
            {lc}
            <span className="n">{(groups.get(lc) || []).length}</span>
          </div>
          {(groups.get(lc) || []).map((c) => (
            <div
              key={c.lead_id}
              className={"board-card" + (dragId === c.lead_id ? " dragging" : "")}
              draggable
              onDragStart={() => setDragId(c.lead_id)}
              onDragEnd={() => {
                setDragId(null);
                setOverCol(null);
              }}
              onClick={() => onOpen(c.lead_id)}
            >
              <div className="bc-co">
                {c.company_name || "—"} <span className="cell-mut">{c.country || ""}</span>
              </div>
              <div className="mono">{c.lead_id}</div>
              <div className="bc-meta">
                {c.sequence_step ? <Chip>{c.sequence_step}</Chip> : null}
                {c.followup_day != null ? <Chip>第{c.followup_day}天</Chip> : null}
                {c.overdue ? <Chip tone="danger">逾期{c.overdue_days}天</Chip> : null}
                {c.tier ? (
                  <Chip tone="blue">
                    {c.tier}
                    {c.fit_score != null ? " · " + c.fit_score : ""}
                  </Chip>
                ) : null}
              </div>
              <div className="bc-line">{c.next_touch_at ? "下次跟进 " + c.next_touch_at : "—"}</div>
              {c.contact && (c.contact.name || c.contact.email) ? (
                <div className="bc-line">
                  {c.contact.name || c.contact.email}
                  {c.contact.outreach_ready ? " · 可发" : ""}
                </div>
              ) : null}
            </div>
          ))}
          {(groups.get(lc) || []).length === 0 && <div className="board-empty-hint">拖动卡片到此列</div>}
        </div>
      ))}
    </div>
  );
}
