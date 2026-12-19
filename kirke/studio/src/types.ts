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
export type Msg = { id: string; role: 'user' | 'assistant'; parts: Part[] };

export type Budget = {
  budget_usd: number;
  spent: { chat: number; compaction: number; runs: number; total: number };
  left_usd: number;
  mode: 'normal' | 'eco' | 'deepseek' | 'stop';
  eco_at: number;
  deepseek_at: number;
  turn_cap_usd: number;
};
export type Status = {
  owner: string;
  budget: Budget;
  conversations: { id: number; title: string | null; turns: number; usd: number }[];
  memory_items: number;
};
export type Chat = { id: number; title: string | null; updated_at: string };
export type MemoryItem = {
  id: number;
  kind: 'fact' | 'preference' | 'decision' | 'finding' | 'hypothesis';
  text: string;
  tags: string[];
  evidence: string | null;
  pinned: boolean;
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
};

export type Series = { name: string; points: { x: string; y: number }[]; evidence?: string | null };
export type PlotCard = { card: 'plot'; id: string; title: string; kind: 'line' | 'bar'; y_label?: string | null; x_label?: string | null; series: Series[] };
export type StatsCard = { card: 'stats'; id: string; title?: string | null; items: { label: string; value: string; note?: string | null; evidence?: string | null }[] };
export type TableCard = { card: 'table'; id: string; title: string; columns: string[]; rows: string[][]; source?: string | null };
export type ChartCard = { card: 'chart'; chart: string; title: string; reading: string; svg: string; png: string; evidence: string; source?: string };
export type FileCard = { card: 'file'; id: string; name: string; url: string; bytes: number; note?: string | null };
export type ResearchCard = { card: 'research'; answer: string; sources: { title: string; url: string }[]; files: FileCard[]; plots: PlotCard[]; cost_usd: number };
export type KzaiCard = { card: 'kzai'; answer: string; evidence: string[]; plots: PlotCard[]; cost_usd: number };
export type BoardCard = (PlotCard | StatsCard | TableCard | ChartCard | FileCard | ResearchCard | KzaiCard) & { key: string; turn: number };
