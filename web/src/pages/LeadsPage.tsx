import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { LayoutGrid, List as ListIcon, Search } from "lucide-react";
import { api } from "../api";
import type { Card, LeadsIndexData } from "../types";
import { LeadDrawer } from "../components/LeadDrawer";
import { LeadTable } from "../components/LeadTable";
import { Empty, ErrorView } from "../components/ui";
import { useUI } from "../ui-context";

const LIFECYCLES = ["待筛选", "已评估-入围", "已评估-剔除", "已挖联系人", "信待审核", "联系中", "已回复", "报价中", "已成交", "已放弃", "暂停"];

const SORTS: [string, string][] = [
  ["next_touch", "按下次跟进"],
  ["overdue", "逾期优先"],
  ["followup", "按跟进天数"],
  ["company", "按公司名"],
  ["updated", "按最近更新"],
];

export function LeadsPage() {
  const { date, refreshKey, bump } = useUI();
  const navigate = useNavigate();
  const { leadId } = useParams();
  const [q, setQ] = useState("");
  const [qDebounced, setQDebounced] = useState("");
  const [lifecycle, setLifecycle] = useState("");
  const [sort, setSort] = useState("next_touch");
  const [grouped, setGrouped] = useState(false);
  const [data, setData] = useState<LeadsIndexData | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    const t = setTimeout(() => setQDebounced(q.trim()), 250);
    return () => clearTimeout(t);
  }, [q]);

  useEffect(() => {
    let live = true;
    setError(null);
    api
      .leads({ date, q: qDebounced, lifecycle, sort })
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, [date, qDebounced, lifecycle, sort, refreshKey]);

  const open = (id: string) => navigate("/leads/" + id);
  const close = () => navigate("/leads");

  let groups: [string, Card[]][] = [];
  if (data && grouped) {
    const map = new Map<string, Card[]>();
    data.cards.forEach((c) => {
      const arr = map.get(c.lifecycle) || [];
      arr.push(c);
      map.set(c.lifecycle, arr);
    });
    groups = [...map.entries()].sort((a, b) => LIFECYCLES.indexOf(a[0]) - LIFECYCLES.indexOf(b[0]));
  }

  return (
    <>
      <div className="panel">
        <div className="toolbar">
          <div className="search-wrap">
            <Search size={14} />
            <input
              className="search-input"
              placeholder="搜索公司 / 域名 / 联系人 / 邮箱 / 线索ID…"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          <select className="select" value={lifecycle} onChange={(e) => setLifecycle(e.target.value)}>
            <option value="">全部状态</option>
            {LIFECYCLES.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
          <select className="select" value={sort} onChange={(e) => setSort(e.target.value)}>
            {SORTS.map(([v, label]) => (
              <option key={v} value={v}>
                {label}
              </option>
            ))}
          </select>
          <button className={"btn" + (grouped ? " primary" : "")} onClick={() => setGrouped((g) => !g)}>
            {grouped ? <ListIcon size={13} /> : <LayoutGrid size={13} />} {grouped ? "平铺列表" : "按状态分组"}
          </button>
          <span className="count">{data ? `显示 ${data.count} / 共 ${data.total}` : ""}</span>
        </div>
        {error != null && (
          <div style={{ padding: 12 }}>
            <ErrorView error={error} />
          </div>
        )}
        {!data ? (
          <div className="spin">加载中…</div>
        ) : data.cards.length === 0 ? (
          <Empty>
            <b>没有匹配的线索</b>
            {q || lifecycle ? "试试清空搜索或筛选条件。" : "当前数据目录里还没有线索。"}
          </Empty>
        ) : grouped ? (
          <>
            {groups.map(([lc, cards]) => (
              <div key={lc}>
                <div className="group-title" style={{ padding: "0 12px" }}>
                  {lc} <span className="n">{cards.length}</span>
                </div>
                <LeadTable cards={cards} onOpen={open} />
              </div>
            ))}
          </>
        ) : (
          <LeadTable cards={data.cards} onOpen={open} />
        )}
      </div>
      {leadId && <LeadDrawer leadId={leadId} date={date} refreshKey={refreshKey} onClose={close} onChanged={bump} />}
    </>
  );
}
