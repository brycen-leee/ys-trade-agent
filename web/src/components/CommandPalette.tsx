import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Command } from "cmdk";
import { api } from "../api";
import type { Card } from "../types";
import { StatusPill } from "./ui";
import { localToday, useUI } from "../ui-context";

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (v: boolean) => void }) {
  const navigate = useNavigate();
  const { date, setDate, bump } = useUI();
  const [query, setQuery] = useState("");
  const [qDeb, setQDeb] = useState("");
  const [leads, setLeads] = useState<Card[]>([]);

  useEffect(() => {
    if (!open) {
      setQuery("");
      setQDeb("");
    }
  }, [open]);

  useEffect(() => {
    const t = setTimeout(() => setQDeb(query.trim()), 200);
    return () => clearTimeout(t);
  }, [query]);

  useEffect(() => {
    if (!open) return;
    let live = true;
    api
      .leads({ date, q: qDeb, sort: "next_touch" })
      .then((d) => {
        if (live) setLeads(d.cards.slice(0, 8));
      })
      .catch(() => {
        if (live) setLeads([]);
      });
    return () => {
      live = false;
    };
  }, [open, qDeb, date]);

  if (!open) return null;

  const run = (fn: () => void) => {
    onOpenChange(false);
    fn();
  };

  return (
    <div className="cmdk-overlay" onClick={() => onOpenChange(false)}>
      <div className="cmdk-panel" onClick={(e) => e.stopPropagation()}>
        <Command
          label="命令面板"
          shouldFilter={false}
          onKeyDown={(e) => {
            if (e.key === "Escape") onOpenChange(false);
          }}
        >
          <Command.Input autoFocus placeholder="搜索线索、跳转页面、执行操作…" value={query} onValueChange={setQuery} />
          <Command.List>
            {leads.length > 0 && (
              <Command.Group heading={qDeb ? `线索（匹配 ${leads.length}）` : "线索（最近）"}>
                {leads.map((c) => (
                  <Command.Item
                    key={c.lead_id}
                    value={"lead:" + c.lead_id}
                    onSelect={() => run(() => navigate("/leads/" + c.lead_id))}
                  >
                    <StatusPill lifecycle={c.lifecycle} />
                    <span className="cell-co">{c.company_name || "—"}</span>
                    <span className="mono">{c.lead_id}</span>
                    <span className="cell-mut" style={{ marginLeft: "auto" }}>
                      {c.next_touch_at || ""}
                    </span>
                  </Command.Item>
                ))}
              </Command.Group>
            )}
            {qDeb && leads.length === 0 && <div className="cmdk-nohit">没有名为「{qDeb}」的线索</div>}
            <Command.Group heading="导航">
              <Command.Item value="nav:today" onSelect={() => run(() => navigate("/"))}>
                今日队列
              </Command.Item>
              <Command.Item value="nav:leads" onSelect={() => run(() => navigate("/leads"))}>
                线索列表
              </Command.Item>
              <Command.Item value="nav:review" onSelect={() => run(() => navigate("/review"))}>
                审核队列（确认点②）
              </Command.Item>
              <Command.Item value="nav:calendar" onSelect={() => run(() => navigate("/calendar"))}>
                跟进日历
              </Command.Item>
            </Command.Group>
            <Command.Group heading="操作">
              <Command.Item value="act:refresh" onSelect={() => run(bump)}>
                刷新数据
              </Command.Item>
              <Command.Item value="act:today" onSelect={() => run(() => setDate(localToday()))}>
                日期切到今天
              </Command.Item>
              <Command.Item
                value="act:classic"
                onSelect={() =>
                  run(() => {
                    window.location.href = "/today";
                  })
                }
              >
                打开经典版页面
              </Command.Item>
            </Command.Group>
          </Command.List>
        </Command>
      </div>
    </div>
  );
}
