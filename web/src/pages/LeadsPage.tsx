import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { BookmarkPlus, Kanban, LayoutGrid, List as ListIcon, Search, X } from "lucide-react";
import { api } from "../api";
import type { Card, LeadsIndexData } from "../types";
import { BoardView } from "../components/BoardView";
import { ColumnSettings } from "../components/ColumnSettings";
import { HeaderFilter } from "../components/HeaderFilter";
import { LeadDrawer } from "../components/LeadDrawer";
import { LEAD_TABLE_COLUMNS, LeadTable, type Selection } from "../components/LeadTable";
import { Banner, Empty, ErrorView } from "../components/ui";
import { useColumnPrefs } from "../hooks";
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
  const prefs = useColumnPrefs();

  const q = sp.get("q") || "";
  const lifecycle = sp.get("lifecycle") || "";
  const sort = sp.get("sort") || "next_touch";
  const overdue = sp.get("overdue") || "";
  const tier = sp.get("tier") || "";
  const outreach = sp.get("outreach") || "";
  const campaign = sp.get("campaign") || "";
  const grouped = sp.get("grouped") === "1";
  const view = sp.get("view") || "list";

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
  const [busy, setBusy] = useState(false);
  const [replyType, setReplyType] = useState("positive");
  const [bulkMsg, setBulkMsg] = useState<string | null>(null);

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

  const open = (id: string) => navigate("/leads/" + id + (sp.toString() ? "?" + sp.toString() : ""));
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

  async function runBulk(action: string, extra: Record<string, string> = {}) {
    const ids = [...selected];
    if (ids.length === 0) return;
    let ext = { ...extra };
    if (action === "pause") {
      const r = window.prompt("暂停原因", "客户暂停");
      if (r == null) return;
      ext = { ...ext, reason: r.trim() };
    }
    if (action === "abandon") {
      const r = window.prompt("放弃原因（邮箱失效/无回复/明确拒绝/无认证资质/价格不匹配/同行/其他）", "无回复");
      if (r == null) return;
      ext = { ...ext, reason: r.trim() };
    }
    setBusy(true);
    setBulkMsg(null);
    try {
      const res = await api.bulk({ action, lead_ids: ids, date, ...ext });
      const fails = res.failed.slice(0, 3).map((f) => `${f.lead_id}: ${f.error}`).join("; ");
      setBulkMsg(`批量完成：成功 ${res.ok_count}，失败 ${res.failed_count}${fails ? "（" + fails + "）" : ""}`);
      setSelected(new Set());
      bump();
    } catch (e: any) {
      setBulkMsg("批量操作失败：" + JSON.stringify(e.payload || String(e)));
    } finally {
      setBusy(false);
    }
  }

  async function onSaveView() {
    const params: Record<string, string> = {};
    new URLSearchParams(sp).forEach((v, k) => {
      if (v) params[k] = v;
    });
    if (Object.keys(params).length === 0) {
      window.alert("先设置搜索 / 筛选 / 排序 / 分组条件，再保存为视图");
      return;
    }
    const name = window.prompt("视图名称（同名覆盖）", "");
    if (!name || !name.trim()) return;
    try {
      await api.viewSave(name.trim(), params);
      setBulkMsg(`已保存视图「${name.trim()}」`);
      bump();
    } catch (e: any) {
      window.alert("保存视图失败：" + JSON.stringify(e.payload || String(e)));
    }
  }

  const chips: { key: string; label: string; clear: () => void }[] = [];
  if (q)
    chips.push({
      key: "q",
      label: `搜索: ${q}`,
      clear: () => {
        update({ q: null });
        setQInput("");
      },
    });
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

  const colPrefs = { isVisible: prefs.isVisible, widths: prefs.widths, setWidth: prefs.setWidth };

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
          <button className={"btn" + (view !== "board" ? " primary" : "")} onClick={() => update({ view: null })}>
            <ListIcon size={13} /> 列表
          </button>
          <button className={"btn" + (view === "board" ? " primary" : "")} onClick={() => update({ view: "board", grouped: null })}>
            <Kanban size={13} /> 看板
          </button>
          {view !== "board" && (
            <button className={"btn" + (grouped ? " primary" : "")} onClick={() => update({ grouped: grouped ? null : "1" })}>
              {grouped ? <ListIcon size={13} /> : <LayoutGrid size={13} />} {grouped ? "平铺列表" : "按状态分组"}
            </button>
          )}
          <ColumnSettings
            cols={LEAD_TABLE_COLUMNS.filter((c) => c.key !== "task" && c.key !== "company")}
            isVisible={prefs.isVisible}
            toggle={prefs.toggle}
            onResetWidths={prefs.resetWidths}
          />
          <button className="btn" onClick={onSaveView}>
            <BookmarkPlus size={13} /> 保存视图
          </button>
          <span className="count">{data ? `显示 ${data.count} / 共 ${data.total}` : ""}</span>
        </div>

        {selected.size > 0 && (
          <div className="bulkbar">
            <span className="bulk-count">已选 {selected.size} 项</span>
            <button className="btn" disabled={busy} onClick={() => runBulk("advance_followup")}>
              推进跟进
            </button>
            <span className="bulk-reply">
              <select className="select" value={replyType} onChange={(e) => setReplyType(e.target.value)}>
                <option value="positive">正面询价</option>
                <option value="info">索要资料</option>
                <option value="unsubscribe">婉拒/退订</option>
                <option value="bounce">退信</option>
              </select>
              <button className="btn" disabled={busy} onClick={() => runBulk("log_reply", { reply_type: replyType })}>
                记录回复
              </button>
            </span>
            <button className="btn" disabled={busy} onClick={() => runBulk("pause")}>
              暂停
            </button>
            <button className="btn danger" disabled={busy} onClick={() => runBulk("abandon")}>
              放弃
            </button>
            <button className="btn ghost" onClick={() => setSelected(new Set())}>
              清除选择
            </button>
          </div>
        )}

        {bulkMsg && (
          <div style={{ padding: "8px 12px 0" }}>
            <Banner tone="ok">{bulkMsg}</Banner>
          </div>
        )}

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
            <button
              className="btn ghost"
              style={{ padding: "2px 8px", fontSize: 12 }}
              onClick={() => {
                update({ q: null, lifecycle: null, overdue: null, tier: null, outreach: null, campaign: null });
                setQInput("");
              }}
            >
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
        ) : view === "board" ? (
          <BoardView cards={data.cards} date={date} onOpen={open} onChanged={bump} />
        ) : grouped ? (
          <>
            {groups.map(([lc, cards]) => (
              <div key={lc}>
                <div className="group-title" style={{ padding: "0 12px" }}>
                  {lc} <span className="n">{cards.length}</span>
                </div>
                <LeadTable cards={cards} date={date} onOpen={open} onChanged={bump} headerFilters={headerFilters} colPrefs={colPrefs} />
              </div>
            ))}
          </>
        ) : (
          <LeadTable
            cards={data.cards}
            date={date}
            onOpen={open}
            onChanged={bump}
            selection={selection}
            headerFilters={headerFilters}
            colPrefs={colPrefs}
          />
        )}
      </div>
      {leadId && <LeadDrawer leadId={leadId} date={date} refreshKey={refreshKey} onClose={close} onChanged={bump} />}
    </>
  );
}
