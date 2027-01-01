# web/ — 工作台前端（React SPA）

Twenty 风格的工作台界面（左侧导航 + 密集表格 + 搜索/筛选/排序 + 右侧详情抽屉），
消费 `yslg serve` 的 `/api/*` 与 `/events`（SSE）。

## 开发

```bash
cd web
npm install            # Node 22（仅构建时需要）
npm run dev            # http://localhost:5173 ，/api 与 /events 代理到 127.0.0.1:8765
# 另开终端：uv run yslg serve    （API/SSE 后端）
```

## 构建（产物随包提交，运行时不需要 Node）

```bash
npm run build          # tsc --noEmit && vite build → ../src/yslg/adapters/web/spa/
```

FastAPI 自动托管 `src/yslg/adapters/web/spa/`：`/app/*`（深链回退到 index.html），`/app/assets/*`；
根路径 `/` 重定向到 `/app/`。经典 Jinja 页面保留在 `/today` `/leads/{id}` 等，入口在侧栏「经典版页面」。

## 结构

- `src/App.tsx`：侧栏 + 顶栏（日期/刷新）+ 路由（`/` 今日队列、`/leads[/:id]`、`/review[/:id]`、`/calendar`）
- `src/pages/`：TodayPage / LeadsPage / ReviewPage / CalendarPage
- `src/components/`：LeadTable（列表）、LeadDrawer（线索详情+快捷动作）、ReviewDrawer（S5 确认卡+批准/退回）、ui
- `src/api.ts` / `src/types.ts`：HTTP 封装与 CardView/ReviewCard 类型；`src/styles.css`：设计 tokens 与组件样式
