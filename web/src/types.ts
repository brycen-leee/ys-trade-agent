export type Contact = {
  name?: string | null;
  title?: string | null;
  email?: string | null;
  email_status?: string | null;
  email_confidence?: string | null;
  outreach_ready?: boolean;
};

export type ScheduleStep = { step: string; day: number; due?: string | null; done: boolean };

export type Activity = {
  activity_id?: string | null;
  date?: string | null;
  type?: string | null;
  summary?: string | null;
  operator?: string | null;
  payload?: unknown;
};

export type Card = {
  as_of?: string;
  lead_id: string;
  company_name?: string | null;
  domain?: string | null;
  website?: string | null;
  country?: string | null;
  campaign_id?: string | null;
  owner?: string | null;
  lifecycle: string;
  status: string;
  allowed_targets?: string[];
  sequence_step?: string | null;
  followup_day?: number | null;
  touch_anchor?: string | null;
  next_touch_at?: string | null;
  overdue: boolean;
  overdue_days?: number | null;
  next_action?: string;
  tier?: string | null;
  grade?: string | null;
  fit_score?: number | null;
  decision?: string | null;
  contact: Contact;
  hook?: string | null;
  source_url?: string | null;
  schedule?: ScheduleStep[];
  paused?: { reason?: string | null; until?: string | null } | null;
  draft_hash?: string | null;
  last_updated?: string | null;
  recent_activities?: Activity[];
  workbench_url?: string;
  task_action?: string | null;
  task_due?: string | null;
  task_overdue?: boolean | null;
  send_ready?: boolean | null;
  recipient?: string | null;
};

export type TodayData = { date: string; count: number; overdue_count: number; cards: Card[] };

export type LeadsIndexData = {
  date: string;
  query: string;
  lifecycle: string;
  sort: string;
  campaign?: string;
  overdue?: string;
  tier?: string;
  outreach?: string;
  count: number;
  total: number;
  lifecycles: string[];
  cards: Card[];
};

export type ReviewQueueData = { date: string; count: number; cards: Card[] };

export type CalendarData = {
  start: string;
  end: string;
  days: { date: string; cards: Card[] }[];
  overdue: Card[];
};

export type ReviewCardData = {
  lead_id: string;
  campaign_id?: string | null;
  status: string;
  company: {
    name?: string | null;
    website?: string | null;
    country?: string | null;
    overview?: string | null;
    customer_type?: string | null;
    source?: { channel?: string | null; query?: string | null; url?: string | null };
  };
  scenario?: { code?: string | null; market_path?: string | null; search_language?: string | null };
  evaluation: {
    grade?: string | null;
    total_score?: number | null;
    tier?: string | null;
    decision?: string | null;
    pages_checked?: unknown;
    their_product?: string | null;
    part_hypothesis?: string | null;
    buying_context?: string | null;
    yongsheng_proof?: string | null;
    hook?: string | null;
    hook_source_url?: string | null;
    opportunities?: { component?: string | null; fit?: string | null }[];
    evidence?: { claim?: string | null; source_url?: string | null }[];
    why?: string | null;
  };
  contact: {
    contact_id?: string | null;
    name?: string | null;
    title?: string | null;
    email?: string | null;
    email_status?: string | null;
    confidence?: string | null;
    outreach_eligible?: boolean | null;
    checked_at?: string | null;
    checked_age_days?: number | null;
    email_source_url?: string | null;
    contact_source_url?: string | null;
    linkedin_profile_url?: string | null;
    phone?: string | null;
    whatsapp?: string | null;
  };
  draft?: {
    lead_id?: string | null;
    contact_id?: string | null;
    language?: string | null;
    subject?: string | null;
    alt_subjects?: string[] | null;
    body?: string | null;
    followups?: { day?: number; body?: string }[] | null;
    draft_status?: string | null;
  } | null;
  lint?: { ok?: boolean; word_count?: number; issues?: { issue?: string; severity?: string }[] } | null;
  readiness: { ok: boolean; issues: { issue?: string; [k: string]: unknown }[] };
  draft_hash?: string | null;
};

export type Campaign = {
  campaign_id: string;
  product_sold?: string | null;
  region_target?: string | null;
  scenario_code?: string | null;
  status?: string | null;
  leads: number;
};

export type SavedView = {
  id: string;
  name: string;
  params: Record<string, string>;
  created_at?: string;
  updated_at?: string;
};

export type BulkResult = {
  action: string;
  requested: number;
  ok_count: number;
  failed_count: number;
  ok: { lead_id: string; [k: string]: unknown }[];
  failed: { lead_id: string; error: string; [k: string]: unknown }[];
};

export type ContactRow = {
  contact_id: string;
  lead_id: string;
  full_name?: string | null;
  job_title?: string | null;
  email?: string | null;
  email_status?: string | null;
  email_confidence?: string | null;
  outreach_eligible?: boolean;
  is_primary?: boolean;
  checked_at?: string | null;
  contact_source_url?: string | null;
  email_source_url?: string | null;
  phone?: string | null;
  linkedin_profile_url?: string | null;
  company_name?: string | null;
  domain?: string | null;
  country?: string | null;
  lead_lifecycle?: string | null;
  lead_status?: string | null;
};

export type PatchRow = {
  patch_id: string;
  status?: string | null;
  change_type?: string | null;
  code?: string | null;
  field?: string | null;
  proposed_at?: string | null;
  proposed_by?: string | null;
  evidence?: string | null;
  new_value?: unknown;
};

export type SettingsData = {
  version: string;
  home: string;
  pack: string;
  kb: string;
  data: string;
  sequences: Record<string, unknown>;
};
