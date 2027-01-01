import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import type { ReviewQueueData } from "../types";
import { LeadTable } from "../components/LeadTable";
import { ReviewDrawer } from "../components/ReviewDrawer";
import { Empty, ErrorView } from "../components/ui";
import { useUI } from "../ui-context";

export function ReviewPage() {
  const { date, refreshKey, bump } = useUI();
  const navigate = useNavigate();
  const { leadId } = useParams();
  const [data, setData] = useState<ReviewQueueData | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let live = true;
    setError(null);
    api
      .reviewQueue(date)
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, [date, refreshKey]);

  return (
    <>
      {error != null && <ErrorView error={error} />}
      <div className="panel">
        {!data ? (
          <div className="spin">加载中…</div>
        ) : data.cards.length === 0 ? (
          <Empty>
            <b>当前没有「信待审核」的线索</b>
            开发信提交审核后会出现在这里，逐封看过确认卡再批准。
          </Empty>
        ) : (
          <>
            <div className="toolbar">
              <span style={{ fontWeight: 600, fontSize: 13 }}>待审核开发信</span>
              <span className="count">共 {data.count} 封</span>
            </div>
            <LeadTable
              cards={data.cards}
              date={date}
              onOpen={(id) => navigate("/review/" + id)}
              onChanged={bump}
              inlineStatus={false}
            />
          </>
        )}
      </div>
      {leadId && (
        <ReviewDrawer leadId={leadId} refreshKey={refreshKey} onClose={() => navigate("/review")} onChanged={bump} />
      )}
    </>
  );
}
