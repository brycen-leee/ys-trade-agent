import type { Activity, BulkResult, CalendarData, Campaign, Card, ContactRow, LeadsIndexData, PatchRow, ReviewCardData, ReviewQueueData, SavedView, SettingsData, TodayData } from "./types";

const BASE = "/api";

export class ApiError extends Error {
  payload: Record<string, unknown>;
  constructor(payload: Record<string, unknown>) {
    super(String(payload?.error || "api_error"));
    this.payload = payload;
  }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(BASE + path, init);
  const txt = await r.text();
  let data: unknown = null;
  try {
    data = txt ? JSON.parse(txt) : null;
  } catch {
    data = { raw: txt };
  }
  if (!r.ok) throw new ApiError((data || { error: "http_" + r.status }) as Record<string, unknown>);
  return data as T;
}

function qs(params: Record<string, string | undefined>): string {
  const u = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "") u.set(k, v);
  });
  return u.toString();
}

export const api = {
  today: (date: string) => req<TodayData>(`/today?date=${encodeURIComponent(date)}`),
  leads: (p: {
    date: string;
    q?: string;
    lifecycle?: string;
    sort?: string;
    campaign?: string;
    overdue?: string;
    tier?: string;
    outreach?: string;
  }) =>
    req<LeadsIndexData>(
      `/leads?${qs({
        date: p.date,
        q: p.q,
        lifecycle: p.lifecycle,
        sort: p.sort,
        campaign: p.campaign,
        overdue: p.overdue,
        tier: p.tier,
        outreach: p.outreach,
      })}`
    ),
  card: (id: string, date: string) => req<Card>(`/leads/${encodeURIComponent(id)}?date=${encodeURIComponent(date)}`),
  timeline: (id: string) => req<{ timeline: Activity[] }>(`/leads/${encodeURIComponent(id)}/timeline`),
  reviewQueue: (date: string) => req<ReviewQueueData>(`/review-queue?date=${encodeURIComponent(date)}`),
  reviewCard: (id: string) => req<ReviewCardData>(`/review/${encodeURIComponent(id)}`),
  approve: (id: string) => req<Record<string, unknown>>(`/review/${encodeURIComponent(id)}/approve?operator=user`, { method: "POST" }),
  requestChanges: (id: string, note: string) =>
    req<Record<string, unknown>>(`/review/${encodeURIComponent(id)}/request-changes?note=${encodeURIComponent(note)}`, { method: "POST" }),
  setStatus: (id: string, p: { to: string; date: string; reason?: string; operator?: string }) =>
    req<Record<string, unknown>>(`/leads/${encodeURIComponent(id)}/status?${qs({ to: p.to, date: p.date, reason: p.reason, operator: p.operator || "user" })}`, { method: "POST" }),
  logReply: (id: string, replyType: string, date: string) =>
    req<Record<string, unknown>>(`/leads/${encodeURIComponent(id)}/reply?${qs({ reply_type: replyType, date, operator: "user" })}`, { method: "POST" }),
  calendar: (date: string) => req<CalendarData>(`/calendar?${qs({ date, days: "14" })}`),
  campaigns: () => req<{ campaigns: Campaign[] }>("/campaigns"),
  bulk: (payload: { action: string; lead_ids: string[]; date?: string; reply_type?: string; reason?: string; until?: string }) =>
    req<BulkResult>("/bulk", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }),
  views: () => req<{ count: number; views: SavedView[] }>("/views"),
  viewSave: (name: string, params: Record<string, string>) =>
    req<SavedView>("/views", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, params }) }),
  viewDelete: (id: string) => req<Record<string, unknown>>(`/views/${encodeURIComponent(id)}`, { method: "DELETE" }),
  contacts: (p: { q?: string; outreach?: string }) =>
    req<{ query: string; outreach: string; count: number; total: number; contacts: ContactRow[] }>(
      `/contacts?${qs({ q: p.q, outreach: p.outreach })}`
    ),
  patches: () => req<{ count: number; patches: PatchRow[] }>("/patches"),
  settings: () => req<SettingsData>("/settings"),
};
