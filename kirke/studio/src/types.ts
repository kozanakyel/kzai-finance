// What the Studio API sends (app/studio/app.py) and what the UI keeps.

export type ToolPart = {
  kind: 'tool';
  id: string;
  name: string;
  input?: unknown;
  output?: any;
  state: 'running' | 'done' | 'error';
  error?: string;
};
export type TextPart = { kind: 'text'; id: string; text: string };
export type Part = TextPart | ToolPart;
export type ActivityEvent = {
  n: number;
  kind: string;
  agent: string;
  t: number;
  model?: string | null;
  tool?: string;
  id?: string;
  text?: string | null;
  say?: string | null;
  ok?: boolean;
  tokens_in?: number;
  tokens_out?: number;
  cost_usd?: number;
  seconds?: number;
};
export type AgentTotals = { agent: string; model: string | null; requests: number; tools: number; tokens_in: number; tokens_out: number; cost_usd: number; seconds: number; runs: number };
export type ActivitySummary = { agents: AgentTotals[]; seconds: number; tokens_in: number; tokens_out: number; cost_usd: number; requests: number; tools: number };
export type Msg = { id: string; role: 'user' | 'assistant'; parts: Part[]; activity?: ActivityEvent[]; summary?: ActivitySummary | null; cost?: number; model?: string };

export type Budget = {
  budget_usd: number;
  spent: { chat: number; compaction: number; runs: number; total: number };
  left_usd: number;
  mode: 'normal' | 'eco' | 'deepseek' | 'stop';
  eco_at: number;
  deepseek_at: number;
  turn_cap_usd: number;
  model: string;
  scope?: 'month' | 'trial';
};
export type Status = {
  email: string;
  name: string;
  role: 'owner' | 'guest';
  budget: Budget;
  conversations: { id: number; title: string | null; turns: number; usd: number }[];
  memory_items: number;
};
export type Chat = { id: number; title: string | null; updated_at: string };
export type MemoryItem = {
  id: number;
  kind: 'profile' | 'preference' | 'decision' | 'open' | 'finding' | 'hypothesis' | 'fact';
  text: string;
  tags: string[];
  evidence: string | null;
  pinned: boolean;
  conversation_id?: number | null;
  chat_title?: string | null;
  auto?: boolean;
  created_at: string | null;
};
export type TurnDone = {
  conversation_id: number;
  turn: number;
  cost_usd: number;
  model: string;
  mode: string;
  compacted: { upto_seq: number } | null;
  budget: Budget;
  activity: ActivitySummary | null;
};
export type TurnCost = { turn: number; cost: { total_usd?: number; mode?: string; activity?: ActivitySummary } };

export type Series = { name: string; points: { x: string; y: number }[]; evidence?: string | null };
export type PlotCard = { card: 'plot'; id: string; title: string; kind: 'line' | 'bar'; y_label?: string | null; x_label?: string | null; series: Series[] };
export type StatsCard = { card: 'stats'; id: string; title?: string | null; items: { label: string; value: string; note?: string | null; evidence?: string | null }[] };
export type TableCard = { card: 'table'; id: string; title: string; columns: string[]; rows: string[][]; source?: string | null };
export type ChartCard = { card: 'chart'; chart: string; title: string; reading: string; svg: string; png: string; evidence: string; source?: string };
export type FileCard = { card: 'file'; id: string; name: string; url: string; bytes: number; note?: string | null };
export type ResearchCard = { card: 'research'; answer: string; sources: { title: string; url: string }[]; files: FileCard[]; plots: PlotCard[]; cost_usd: number };
export type KzaiCard = { card: 'kzai'; answer: string; evidence: string[]; plots: PlotCard[]; cost_usd: number };
export type VegaCard = { card: 'vega'; id: string; title: string; reading: string; sources: string[]; spec: Record<string, unknown> };
export type HtmlCard = { card: 'html'; id: string; title: string; html: string; sources: string[]; height: number; data?: unknown; libs?: string[] };
export type BoardCard = (PlotCard | StatsCard | TableCard | ChartCard | FileCard | ResearchCard | KzaiCard | VegaCard | HtmlCard) & { key: string; turn: number };
export type Member = {
  id: number;
  email: string;
  name: string;
  role: 'owner' | 'guest';
  status: 'pending' | 'active' | 'rejected' | 'revoked';
  budget_usd: number | null;
  note: string | null;
  source: string | null;
  requested_at: string | null;
  decided_at: string | null;
  spent_usd?: number;
  exhausted: boolean;
  access_synced: boolean;
  welcomed: boolean;
};
