import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import {
  Building2,
  CalendarDays,
  Check,
  ExternalLink,
  FileText,
  Inbox,
  Megaphone,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Users,
} from "lucide-react";
import { TodayPage } from "./pages/TodayPage";
import { LeadsPage } from "./pages/LeadsPage";
import { ReviewPage } from "./pages/ReviewPage";
import { CalendarPage } from "./pages/CalendarPage";
import { ContactsPage } from "./pages/ContactsPage";
import { CampaignsPage } from "./pages/CampaignsPage";
import { PatchesPage } from "./pages/PatchesPage";
import { SettingsPage } from "./pages/SettingsPage";
import { CommandPalette } from "./components/CommandPalette";
import { api } from "./api";
import type { Campaign, SavedView } from "./types";
import { UIContext, localToday, useUI } from "./ui-context";

const FILTER_KEYS = ["q", "lifecycle", "overdue", "tier", "outreach", "campaign", "grouped", "view"];

function SubItem({ to, label, count, active }: { to: string; label: string; count?: number; active?: boolean }) {
  return (
    <Link to={to} className={"subpanel-item" + (active ? " active" : "")}>
      <span className="subpanel-label">{label}</span>
      {count != null ? <span className="cnt">{count}</span> : null}
    </Link>
  );
}

function Shell() {
  const location = useLocation();
  const { date, setDate, refreshKey, bump } = useUI();
  const path = location.pathname;
  const curParams = new URLSearchParams(location.search);
  const activeSection = path.startsWith("/leads")
    ? "leads"
    : path.startsWith("/contacts")
      ? "contacts"
      : path.startsWith("/review")
        ? "review"
        : path.startsWith("/calendar")
          ? "calendar"
          : path.startsWith("/campaigns")
            ? "campaigns"
            : path.startsWith("/patches")
              ? "patches"
              : path.startsWith("/settings")
                ? "settings"
                : "today";
  const TITLES: Record<string, string> = {
    today: "今日队列",
    leads: "线索",
    contacts: "联系人",
    review: "审核队列",
    calendar: "跟进日历",
    campaigns: "Campaigns",
    patches: "知识补丁",
    settings: "设置",
  };
  const title = TITLES[activeSection] || "今日队列";

  const [wsOpen, setWsOpen] = useState(false);
  const wsRef = useRef<HTMLDivElement>(null);
  const [camps, setCamps] = useState<Campaign[]>([]);
  const [views, setViews] = useState<SavedView[]>([]);
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    if (!wsOpen) return;
    function onDown(e: MouseEvent) {
      if (wsRef.current && !wsRef.current.contains(e.target as Node)) setWsOpen(false);
    }
    window.addEventListener("mousedown", onDown);
    return () => window.removeEventListener("mousedown", onDown);
  }, [wsOpen]);

  useEffect(() => {
    let live = true;
    api
      .campaigns()
      .then((d) => live && setCamps(d.campaigns || []))
      .catch(() => {});
    api
      .views()
      .then((d) => live && setViews(d.views || []))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [refreshKey]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((o) => !o);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function viewActive(to: string): boolean {
    const [p, qs] = to.split("?");
    if (p !== path) return false;
    const sp = new URLSearchParams(qs || "");
    for (const k of FILTER_KEYS) {
      if ((sp.get(k) || "") !== (curParams.get(k) || "")) return false;
    }
    return true;
  }

  const campTo = (id: string) => "/leads?campaign=" + encodeURIComponent(id);

  return (
    <div className="app">
      <aside className="rail">
        <div style={{ position: "relative" }}>
          <button className="rail-ws" onClick={() => setWsOpen((o) => !o)} title="切换工作区">
            YS
          </button>
          {wsOpen && (
            <div className="popmenu" ref={wsRef}>
              <div className="popmenu-head">工作区</div>
              <button className="popmenu-item active" onClick={() => setWsOpen(false)}>
                <span className="ws-avatar sm">YS</span>
                <span style={{ flex: 1, textAlign: "left" }}>甬升机械 · 外贸获客</span>
                <Check size={14} />
              </button>
              <div className="popmenu-sep" />
              <a className="popmenu-item" href="/today">
                <ExternalLink size={14} /> 经典版页面
              </a>
              <Link className="popmenu-item" to="/settings" onClick={() => setWsOpen(false)}>
                <Settings size={14} /> 设置
              </Link>
              <a className="popmenu-item" href="/docs" target="_blank" rel="noopener">
                <ExternalLink size={14} /> API 文档
              </a>
              <div className="popmenu-foot">v3.2.0.dev0</div>
            </div>
          )}
        </div>
        <Link to="/" className={"rail-btn" + (activeSection === "today" ? " active" : "")} title="今日队列">
          <Inbox size={18} />
        </Link>
        <Link to="/leads" className={"rail-btn" + (activeSection === "leads" ? " active" : "")} title="线索">
          <Building2 size={18} />
        </Link>
        <Link to="/contacts" className={"rail-btn" + (activeSection === "contacts" ? " active" : "")} title="联系人">
          <Users size={18} />
        </Link>
        <Link to="/review" className={"rail-btn" + (activeSection === "review" ? " active" : "")} title="审核队列">
          <ShieldCheck size={18} />
        </Link>
        <Link to="/calendar" className={"rail-btn" + (activeSection === "calendar" ? " active" : "")} title="跟进日历">
          <CalendarDays size={18} />
        </Link>
        <Link to="/campaigns" className={"rail-btn" + (activeSection === "campaigns" ? " active" : "")} title="Campaigns">
          <Megaphone size={18} />
        </Link>
        <Link to="/patches" className={"rail-btn" + (activeSection === "patches" ? " active" : "")} title="知识补丁">
          <FileText size={18} />
        </Link>
        <div className="rail-spacer" />
        <Link to="/settings" className={"rail-btn" + (activeSection === "settings" ? " active" : "")} title="设置">
          <Settings size={18} />
        </Link>
      </aside>

      <aside className="subpanel">
        <div className="subpanel-ws">
          <span className="ws-avatar sm">YS</span>
          <span className="name">甬升机械 · 外贸获客</span>
        </div>

        {activeSection === "today" && (
          <>
            <div className="subpanel-section">队列</div>
            <SubItem to="/" label="今日队列" active={viewActive("/")} />
            <SubItem to="/leads?overdue=1" label="逾期线索" active={viewActive("/leads?overdue=1")} />
            <SubItem to={"/leads?lifecycle=" + encodeURIComponent("信待审核")} label="信待审核" active={viewActive("/leads?lifecycle=" + encodeURIComponent("信待审核"))} />
          </>
        )}

        {activeSection === "leads" && (
          <>
            <div className="subpanel-section">视图</div>
            <SubItem to="/leads" label="全部线索" active={viewActive("/leads")} />
            <SubItem to="/leads?overdue=1" label="逾期线索" active={viewActive("/leads?overdue=1")} />
            <SubItem to={"/leads?lifecycle=" + encodeURIComponent("信待审核")} label="信待审核" active={viewActive("/leads?lifecycle=" + encodeURIComponent("信待审核"))} />
            <SubItem to="/leads?outreach=1" label="仅可发联系人" active={viewActive("/leads?outreach=1")} />
            <SubItem to="/leads?grouped=1" label="按状态分组" active={viewActive("/leads?grouped=1")} />
            <div className="subpanel-section">我的视图</div>
            {views.length === 0 && <div className="subpanel-empty">暂无保存的视图</div>}
            {views.map((v) => {
              const qs = new URLSearchParams(v.params).toString();
              const active = viewActive("/leads?" + qs);
              return (
                <div key={v.id} className={"subpanel-item" + (active ? " active" : "")}>
                  <Link to={"/leads?" + qs} className="subpanel-label" style={{ flex: 1 }}>
                    {v.name}
                  </Link>
                  <button
                    className="cnt-btn"
                    title="删除视图"
                    onClick={async () => {
                      if (!window.confirm("删除视图「" + v.name + "」？")) return;
                      try {
                        await api.viewDelete(v.id);
                        bump();
                      } catch {}
                    }}
                  >
                    ×
                  </button>
                </div>
              );
            })}
            <div className="subpanel-section">Campaigns</div>
            {camps.length === 0 && <div className="subpanel-empty">暂无 campaign</div>}
            {camps.map((c) => (
              <SubItem
                key={c.campaign_id}
                to={campTo(c.campaign_id)}
                label={c.campaign_id}
                count={c.leads}
                active={viewActive(campTo(c.campaign_id))}
              />
            ))}
          </>
        )}

        {activeSection === "review" && (
          <>
            <div className="subpanel-section">审核</div>
            <SubItem to="/review" label="待审核列表" active={viewActive("/review")} />
          </>
        )}

        {activeSection === "calendar" && (
          <>
            <div className="subpanel-section">日历</div>
            <SubItem to="/calendar" label="未来 14 天" active={viewActive("/calendar")} />
          </>
        )}

        {activeSection === "contacts" && (
          <>
            <div className="subpanel-section">视图</div>
            <SubItem to="/contacts" label="全部联系人" active={viewActive("/contacts")} />
            <SubItem to="/contacts?outreach=1" label="仅可发联系人" active={viewActive("/contacts?outreach=1")} />
          </>
        )}

        {activeSection === "campaigns" && (
          <>
            <div className="subpanel-section">Campaigns</div>
            <SubItem to="/campaigns" label="全部 Campaign" active={viewActive("/campaigns")} />
          </>
        )}

        {activeSection === "patches" && (
          <>
            <div className="subpanel-section">知识运营</div>
            <SubItem to="/patches" label="全部提案" active={viewActive("/patches")} />
          </>
        )}

        {activeSection === "settings" && (
          <>
            <div className="subpanel-section">设置</div>
            <SubItem to="/settings" label="基本信息" active={viewActive("/settings")} />
          </>
        )}

        <div className="subpanel-foot">
          <a href="/today">经典版页面 ↗</a>
          <span>v3.2.0.dev0</span>
        </div>
      </aside>

      <div className="main">
        <div className="topbar">
          <h1>{title}</h1>
          <span className="spacer" />
          <button className="kbtn" onClick={() => setPaletteOpen(true)}>
            <Search size={13} /> 搜索或跳转… <kbd>⌘K</kbd>
          </button>
          <label className="cell-mut" style={{ display: "flex", alignItems: "center", gap: 6 }}>
            日期
            <input
              className="date-input"
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value || localToday())}
            />
          </label>
          <button className="btn" onClick={bump}>
            <RefreshCw size={13} /> 刷新
          </button>
        </div>
        <div className="content">
          <Routes>
            <Route path="/" element={<TodayPage />} />
            <Route path="/today" element={<TodayPage />} />
            <Route path="/leads" element={<LeadsPage />} />
            <Route path="/leads/:leadId" element={<LeadsPage />} />
            <Route path="/review" element={<ReviewPage />} />
            <Route path="/review/:leadId" element={<ReviewPage />} />
            <Route path="/calendar" element={<CalendarPage />} />
            <Route path="/contacts" element={<ContactsPage />} />
            <Route path="/campaigns" element={<CampaignsPage />} />
            <Route path="/patches" element={<PatchesPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </div>
      </div>

      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
    </div>
  );
}

export default function App() {
  const [date, setDate] = useState(localToday());
  const [refreshKey, setRefreshKey] = useState(0);
  const bump = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    if (!window.EventSource) return;
    const es = new EventSource("/events");
    es.addEventListener("refresh", bump);
    return () => es.close();
  }, [bump]);

  const ctx = useMemo(() => ({ date, setDate, refreshKey, bump }), [date, refreshKey, bump]);

  return (
    <UIContext.Provider value={ctx}>
      <BrowserRouter basename="/app">
        <Shell />
      </BrowserRouter>
    </UIContext.Provider>
  );
}
