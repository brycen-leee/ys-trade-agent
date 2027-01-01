import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { TodayData } from "../types";
import { LeadDrawer } from "../components/LeadDrawer";
import { LeadTable } from "../components/LeadTable";
import { Empty, ErrorView } from "../components/ui";
import { useUI } from "../ui-context";

export function TodayPage() {
  const { date, refreshKey, bump } = useUI();
  const [data, setData] = useState<TodayData | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setError(null);
    api
      .today(date)
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, [date, refreshKey]);

  return (
    <>
      <div className="kpis">
        <div className="kpi">
          <div className="k-label">今日到期</div>
          <div className="k-value">{data ? data.count : "…"}</div>
        </div>
        <div className="kpi">
          <div className="k-label">已逾期</div>
          <div className="k-value danger">{data ? data.overdue_count : "…"}</div>
        </div>
        <div className="kpi">
          <div className="k-label">待处理（未逾期）</div>
          <div className="k-value">{data ? Math.max(0, data.count - data.overdue_count) : "…"}</div>
        </div>
      </div>
      {error != null && <ErrorView error={error} />}
      <div className="panel">
        {!data ? (
          <div className="spin">加载中…</div>
        ) : data.cards.length === 0 ? (
          <Empty>
            <b>今日无到期事项</b>
            可去 <Link to="/leads" style={{ color: "var(--accent)" }}>线索列表</Link> 查看全部线索，或到{" "}
            <Link to="/calendar" style={{ color: "var(--accent)" }}>跟进日历</Link> 看后续排期。
          </Empty>
        ) : (
          <LeadTable cards={data.cards} date={date} showTask onOpen={setOpenId} onChanged={bump} />
        )}
      </div>
      {openId && (
        <LeadDrawer leadId={openId} date={date} refreshKey={refreshKey} onClose={() => setOpenId(null)} onChanged={bump} />
      )}
    </>
  );
}
