import { useCallback, useEffect, useMemo, useState } from "react";
import { BrowserRouter, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { CalendarDays, Inbox, List as ListIcon, RefreshCw, ShieldCheck } from "lucide-react";
import { TodayPage } from "./pages/TodayPage";
import { LeadsPage } from "./pages/LeadsPage";
import { ReviewPage } from "./pages/ReviewPage";
import { CalendarPage } from "./pages/CalendarPage";
import { UIContext, localToday, useUI } from "./ui-context";

function navClass({ isActive }: { isActive: boolean }) {
  return "nav-item" + (isActive ? " active" : "");
}

function Shell() {
  const location = useLocation();
  const { date, setDate, bump } = useUI();
  const path = location.pathname;
  const title = path.startsWith("/leads")
    ? "线索"
    : path.startsWith("/review")
      ? "审核队列"
      : path.startsWith("/calendar")
        ? "跟进日历"
        : "今日队列";

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">YS</span> 甬升获客工作台
        </div>
        <div className="nav-section">工作区</div>
        <NavLink to="/" end className={navClass}>
          <Inbox size={16} /> 今日队列
        </NavLink>
        <NavLink to="/leads" className={navClass}>
          <ListIcon size={16} /> 线索
        </NavLink>
        <NavLink to="/review" className={navClass}>
          <ShieldCheck size={16} /> 审核队列
        </NavLink>
        <NavLink to="/calendar" className={navClass}>
          <CalendarDays size={16} /> 跟进日历
        </NavLink>
        <div className="sidebar-foot">
          <a href="/today">经典版页面</a>
          <span>v3.2.0.dev0 · 本地工作台</span>
        </div>
      </aside>
      <div className="main">
        <div className="topbar">
          <h1>{title}</h1>
          <span className="spacer" />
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
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </div>
      </div>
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
