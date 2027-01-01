# web/ — 工作台前端（React SPA）

Twenty 风格的工作台界面，消费 `yslg serve` 的 `/api/*` 与 `/events`（SSE）。

已移植的 Twenty 交互模式：
- **icon rail + 工作区切换 + 二级面板**：左侧窄图标栏（工作区头像可弹出切换菜单），右侧二级面板展示当前 section 的视图（全部/逾期/信待审核/仅可发/按状态分组）与 Campaigns 列表，替代顶部 tab
- **记录表格**：紧凑行高、行 hover 出现复选框（表头全选、已选计数）、列头筛选（状态/下次跟进/评级/联系人）、数字右对齐、状态颜色点胶囊
- **右侧 Side Panel**：点行不跳页，右侧面板看详情/确认卡（Esc 关闭），列表仍可继续点选
- **Cmd+K 命令面板**（cmdk）：搜索线索（走 `/api/leads?q=`）、页面跳转、刷新/切日期/打开经典版
- **字段级筛选 chips**：筛选条件以可删除 chip 显示在表格上方（搜索/状态/Campaign/逾期/评级/仅可发），支持清除单个或全部
- **内容视图全覆盖**：线索（列表/按状态分组/看板拖拽）、联系人（People 视图，含线索状态联动、仅可发筛选）、审核队列、跟进日历、Campaigns、知识补丁、设置（跟进序列/数据路径）
- **看板拖拽**：按 lifecycle 分列，拖拽卡片到目标列会按 `allowed_targets` 映射状态并调 `/api/leads/{id}/status`（暂停/放弃提示原因，无合法流转给出提示）
- **动效**：侧面板滑入、弹层淡入、页面切换淡入、按钮/卡片/行 hover 过渡（复刻 Twenty 的克制动效语言）
- **批量操作条**：勾选行后在表格上方出现批量条：推进跟进 / 记录回复（正面询价·索要资料·婉拒退订·退信）/ 暂停 / 放弃，走 `/api/bulk`，按条返回成功/失败明细（门禁仍在内核强制）
- **行内改状态**：状态胶囊点击弹出「变更状态」菜单（来自 CardView `allowed_targets`，服务端仍校验门禁；暂停/放弃会提示原因），不必进详情
- **自定义列 / 列宽**：工具栏「列」可勾选显隐列，表头右缘拖拽调列宽，「重置列宽」；偏好存 localStorage，各列表页共享
- **保存视图**：工具栏「保存视图」把当前搜索/筛选/排序/分组存为命名视图（`/api/views` → `data/saved_views.json`），显示在二级面板「我的视图」，可点击应用/删除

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

- `src/App.tsx`：icon rail + 工作区切换 + 二级面板 + 顶栏（⌘K 按钮/日期/刷新）+ 路由（`/` 今日队列、`/leads[/:id]`、`/review[/:id]`、`/calendar`）
- `src/pages/`：TodayPage / LeadsPage / ReviewPage / CalendarPage / ContactsPage / CampaignsPage / PatchesPage / SettingsPage
- `src/components/`：LeadTable（选择/列头筛选/状态胶囊/列宽）、BoardView（看板拖拽）、HeaderFilter、ColumnSettings、StatusCell、CommandPalette（cmdk）、LeadDrawer / ReviewDrawer（右侧 Side Panel）、ui
- `src/api.ts` / `src/types.ts`：HTTP 封装与 CardView/ReviewCard 类型；`src/styles.css`：设计 tokens 与组件样式
