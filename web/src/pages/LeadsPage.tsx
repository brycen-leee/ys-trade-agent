import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { LayoutGrid, List as ListIcon, Search, X } from "lucide-react";
import { api } from "../api";
import type { Card, LeadsIndexData } from "../types";
import { HeaderFilter } from "../components/HeaderFilter";
import { LeadDrawer } from "../components/LeadDrawer";
import { LeadTable, type Selection } from "../components/LeadTable";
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

const STATUS_OPTS = [{ value: "", label: "全部状态" }, ...LIFECYCLES.map((l) => ({ value: l, label: l }))];
const OVERDUE_OPTS = [
  { value: "", label: "全部" },
  { value: "1", label: "已逾期" },
  { value: "0", label: "未逾期" },
];
const TIER_OPTS = [
  { value: "", label: "全部" },
  { value: "S", label: "S" },
  { value: "A", label: "A" },
  { value: "B", label: "B" },
  { value: "C", label: "C" },
];
const OUTREACH_OPTS = [
  { value: "", label: "全部" },
  { value: "1", label: "仅可发" },
];

export function LeadsPage() {
  const { date, refreshKey, bump } = useUI();
  const navigate = useNavigate();
  const { leadId } = useParams();
  const [sp, setSp] = useSearchParams();

  const q = sp.get("q") || "";
  const lifecycle = sp.get("lifecycle") || "";
  const sort = sp.get("sort") || "next_touch";
  const overdue = sp.get("overdue") || "";
  const tier = sp.get("tier") || "";
  const outreach = sp.get("outreach") || "";
  const campaign = sp.get("campaign") || "";
  const grouped = sp.get("grouped") === "1";

  function update(patch: Record<string, string | null>) {
    const next = new URLSearchParams(sp);
    Object.entries(patch).forEach(([k, v]) => {
      if (v == null || v === "") next.delete(k);
      else next.set(k, v);
    });
    setSp(next, { replace: true });
  }

  const [qInput, setQInput] = useState(q);
  useEffect(() => {
    setQInput(q);
  }, [q]);

  useEffect(() => {
    const t = setTimeout(() => {
      if (qInput.trim() !== q) update({ q: qInput.trim() || null });
    }, 250);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [qInput]);

  const [data, setData] = useState<LeadsIndexData | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());

  useEffect(() => {
    let live = true;
    setError(null);
    api
      .leads({ date, q, lifecycle, sort, overdue, tier, outreach, campaign })
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, [date, q, lifecycle, sort, overdue, tier, outreach, campaign, refreshKey]);

  useEffect(() => {
    setSelected(new Set());
  }, [date, q, lifecycle, overdue, tier, outreach, campaign]);

  const open = (id: string) => navigate("/leads/" + id);
  const close = () => navigate("/leads" + (sp.toString() ? "?" + sp.toString() : ""));

  const selection: Selection = {
    selected,
    toggle: (id) =>
      setSelected((prev) => {
        const n = new Set(prev);
        if (n.has(id)) n.delete(id);
        else n.add(id);
        return n;
      }),
    toggleAll: () => {
      if (!data) return;
      setSelected((prev) => (prev.size === data.cards.length ? new Set() : new Set(data.cards.map((c) => c.lead_id))));
    },
    allSelected: !!data && data.cards.length > 0 && selected.size === data.cards.length,
  };

  const chips: { key: string; label: string; clear: () => void }[] = [];
  if (q) chips.push({ key: "q", label: `搜索: ${q}`, clear: () => { update({ q: null }); setQInput(""); } });
  if (lifecycle) chips.push({ key: "lifecycle", label: `状态: ${lifecycle}`, clear: () => update({ lifecycle: null }) });
  if (campaign) chips.push({ key: "campaign", label: `Campaign: ${campaign}`, clear: () => update({ campaign: null }) });
  if (overdue) chips.push({ key: "overdue", label: overdue === "1" ? "已逾期" : "未逾期", clear: () => update({ overdue: null }) });
  if (tier) chips.push({ key: "tier", label: `评级: ${tier}`, clear: () => update({ tier: null }) });
  if (outreach === "1") chips.push({ key: "outreach", label: "仅可发联系人", clear: () => update({ outreach: null }) });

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

  const headerFilters = {
    status: <HeaderFilter options={STATUS_OPTS} value={lifecycle} onSelect={(v) => update({ lifecycle: v || null })} />,
    next: <HeaderFilter options={OVERDUE_OPTS} value={overdue} onSelect={(v) => update({ overdue: v || null })} />,
    tier: <HeaderFilter options={TIER_OPTS} value={tier} onSelect={(v) => update({ tier: v || null })} />,
    contact: <HeaderFilter options={OUTREACH_OPTS} value={outreach} onSelect={(v) => update({ outreach: v || null })} />,
  };

  return (
    <>
      <div className="panel">
        <div className="toolbar">
          <div className="search-wrap">
            <Search size={14} />
            <input
              className="search-input"
              placeholder="搜索公司 / 域名 / 联系人 / 邮箱 / 线索ID…"
              value={qInput}
              onChange={(e) => setQInput(e.target.value)}
            />
          </div>
          <select className="select" value={sort} onChange={(e) => update({ sort: e.target.value === "next_touch" ? null : e.target.value })}>
            {SORTS.map(([v, label]) => (
              <option key={v} value={v}>
                {label}
              </option>
            ))}
          </select>
          <button className={"btn" + (grouped ? " primary" : "")} onClick={() => update({ grouped: grouped ? null : "1" })}>
            {grouped ? <ListIcon size={13} /> : <LayoutGrid size={13} />} {grouped ? "平铺列表" : "按状态分组"}
          </button>
          {selected.size > 0 && (
            <span className="cell-mut" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              已选 {selected.size} 项
              <button className="btn ghost" style={{ padding: "2px 6px" }} onClick={() => setSelected(new Set())}>
                清除选择
              </button>
            </span>
          )}
          <span className="count">{data ? `显示 ${data.count} / 共 ${data.total}` : ""}</span>
        </div>

        {chips.length > 0 && (
          <div className="filterbar">
            {chips.map((ch) => (
              <span className="fchip" key={ch.key}>
                {ch.label}
                <button onClick={ch.clear} aria-label="移除筛选">
                  <X size={12} />
                </button>
              </span>
            ))}
            <button className="btn ghost" style={{ padding: "2px 8px", fontSize: 12 }} onClick={() => { update({ q: null, lifecycle: null, overdue: null, tier: null, outreach: null, campaign: null }); setQInput(""); }}>
              清除全部
            </button>
          </div>
        )}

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
            {chips.length ? "试试移除部分筛选条件。" : "当前数据目录里还没有线索。"}
          </Empty>
        ) : grouped ? (
          <>
            {groups.map(([lc, cards]) => (
              <div key={lc}>
                <div className="group-title" style={{ padding: "0 12px" }}>
                  {lc} <span className="n">{cards.length}</span>
                </div>
                <LeadTable cards={cards} onOpen={open} headerFilters={headerFilters} />
              </div>
            ))}
          </>
        ) : (
          <LeadTable cards={data.cards} onOpen={open} selection={selection} headerFilters={headerFilters} />
        )}
      </div>
      {leadId && <LeadDrawer leadId={leadId} date={date} refreshKey={refreshKey} onClose={close} onChanged={bump} />}
    </>
  );
}
