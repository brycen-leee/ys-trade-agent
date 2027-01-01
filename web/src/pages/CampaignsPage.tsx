import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import type { Campaign } from "../types";
import { Chip, Empty, ErrorView } from "../components/ui";
import { useUI } from "../ui-context";

export function CampaignsPage() {
  const { refreshKey } = useUI();
  const navigate = useNavigate();
  const [data, setData] = useState<Campaign[] | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let live = true;
    setError(null);
    api
      .campaigns()
      .then((d) => live && setData(d.campaigns || []))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, [refreshKey]);

  return (
    <div className="panel">
      <div className="toolbar">
        <span style={{ fontWeight: 600, fontSize: 13 }}>Campaigns</span>
        <span className="count">{data ? `共 ${data.length} 个` : ""}</span>
      </div>
      {error != null && (
        <div style={{ padding: 12 }}>
          <ErrorView error={error} />
        </div>
      )}
      {!data ? (
        <div className="spin">加载中…</div>
      ) : data.length === 0 ? (
        <Empty>
          <b>还没有 Campaign</b>
          在 MCP/CLI 用 add_campaign 建档（含 keyword_matrix 自检）。
        </Empty>
      ) : (
        <table className="tbl">
          <thead>
            <tr>
              <th>campaign_id</th>
              <th>售卖产品</th>
              <th>目标地区</th>
              <th>场景</th>
              <th>状态</th>
              <th className="num">线索数</th>
            </tr>
          </thead>
          <tbody>
            {data.map((c) => (
              <tr key={c.campaign_id} onClick={() => navigate("/leads?campaign=" + encodeURIComponent(c.campaign_id))}>
                <td className="lead-first-cell">
                  <span className="mono" style={{ color: "var(--text-2)" }}>
                    {c.campaign_id}
                  </span>
                </td>
                <td>{c.product_sold || "—"}</td>
                <td>{c.region_target || "—"}</td>
                <td>
                  {c.scenario_code ? <Chip tone="blue">{c.scenario_code}</Chip> : <span className="cell-mut">—</span>}
                </td>
                <td>
                  <Chip tone={c.status === "进行中" ? "ok" : undefined}>{c.status || "—"}</Chip>
                </td>
                <td className="num">{c.leads}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
