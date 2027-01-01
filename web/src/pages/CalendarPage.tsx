import { useEffect, useState } from "react";
import { api } from "../api";
import type { CalendarData } from "../types";
import { LeadDrawer } from "../components/LeadDrawer";
import { LeadTable } from "../components/LeadTable";
import { Empty, ErrorView } from "../components/ui";
import { useUI } from "../ui-context";

export function CalendarPage() {
  const { date, refreshKey, bump } = useUI();
  const [data, setData] = useState<CalendarData | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setError(null);
    api
      .calendar(date)
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, [date, refreshKey]);

  const daysWithCards = data ? data.days.filter((d) => d.cards.length > 0) : [];

  return (
    <>
      {error != null && <ErrorView error={error} />}
      {!data ? (
        <div className="spin">加载中…</div>
      ) : data.overdue.length === 0 && daysWithCards.length === 0 ? (
        <div className="panel">
          <Empty>
            <b>未来 14 天内没有安排下次跟进的线索</b>
            检查数据日期或到线索列表查看全部。
          </Empty>
        </div>
      ) : (
        <>
          {data.overdue.length > 0 && (
            <div className="panel" style={{ marginBottom: 14 }}>
              <div className="group-title danger-title" style={{ padding: "10px 12px 0", margin: 0 }}>
                已逾期未处理 <span className="n">{data.overdue.length}</span>
              </div>
              <LeadTable cards={data.overdue} date={date} onOpen={setOpenId} onChanged={bump} />
            </div>
          )}
          {daysWithCards.map((d) => (
            <div className="panel" style={{ marginBottom: 14 }} key={d.date}>
              <div className="group-title" style={{ padding: "10px 12px 0", margin: 0 }}>
                {d.date} {d.date === date ? "（今天）" : ""} <span className="n">{d.cards.length} 条到期</span>
              </div>
              <LeadTable cards={d.cards} date={date} onOpen={setOpenId} onChanged={bump} />
            </div>
          ))}
        </>
      )}
      {openId && (
        <LeadDrawer leadId={openId} date={date} refreshKey={refreshKey} onClose={() => setOpenId(null)} onChanged={bump} />
      )}
    </>
  );
}
