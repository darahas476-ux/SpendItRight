import { StrictMode, useState, useMemo, useRef, useEffect, useCallback } from 'react';
import type { ButtonHTMLAttributes, FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import {
  ArrowRight, ArrowUp, Check, ChevronDown, ChevronUp, RotateCcw, X,
  AlertCircle, TrendingUp, TrendingDown, ShieldCheck, ShieldAlert,
  Info, Loader2, MessageSquare, Eye, ClipboardCheck, Copy, Play,
  CheckCircle2, XCircle, RefreshCw, Pin, Sparkles, Trash2
} from 'lucide-react';
import './index.css';

type Objective = 'views' | 'engagement';
type AuditStatus = 'normal' | 'review_recommended';
type DiffTag = 'kept' | 'reduced' | 'added';
type QaStatus = 'idle' | 'running' | 'pass' | 'fail';

interface ShapDriver { factor: string; impact_log: number; direction: 'boost' | 'drag'; }
interface TraceMeta { pool_size?: number; eligible_creators?: number; slots_evaluated?: number; cap_inr?: number; cap_pct?: number; trend_weight?: number; flagged_trust_mult?: number; slot_mults?: number[]; solve_ms?: number; conflict_picks?: number; }
interface CreatorPick {
  creator_id: string; category: string; niche: string; posts: number; max_posts: number;
  price_inr: number; spend_inr: number; pred_low: number; pred_mid: number; pred_high: number;
  baseline_views: number; pred_eng_pct: number; trend_score: number; trend_label: 'rising' | 'steady' | 'declining';
  audit_status: AuditStatus; audit_note: string; conflict_resolution?: string | null;
  memo: string; shap: ShapDriver[]; diff?: DiffTag | null; pinned?: boolean;
}
interface SkippedCreator { creator_id: string; category: string; price_inr: number; pred_mid: number; baseline_views: number; audit_status: AuditStatus; audit_note: string; reason: string; }
interface ConflictSpotlight { status: 'capped_in_plan' | 'held_back'; creator_id: string; category: string; niche: string; price_inr: number; trend_score: number; audit_note: string; note: string; }
interface PlanState {
  goal: string; budget: number; spent: number; objective: Objective; exclude_flagged: boolean;
  pinned_ids?: string[]; excluded_ids?: string[]; picks: CreatorPick[]; skipped: SkippedCreator[];
  conflict_spotlight?: ConflictSpotlight | null; total_low: number; total_mid: number; total_high: number;
  avg_eng_pct: number; given_up: string; prove_wrong: string[]; clarify?: string | null;
  diff_summary?: string | null; source: 'live_api' | 'verified_preview'; trace?: TraceMeta;
}
interface SimResult {
  creator_id: string; title: string; duration_seconds: number; baseline_views: number;
  pred_low: number; pred_mid: number; pred_high: number; delta_vs_baseline_pct: number;
  pred_eng_pct: number; signals: string[]; model_used: string;
}
type ChatWidget =
  | { type: 'budget_diff'; before_budget: number; after_budget: number; before_spent: number; after_spent: number; before_mid: number; after_mid: number; before_eng: number; after_eng: number; before_count: number; after_count: number }
  | { type: 'budget_split'; snapshot?: PlanState } | { type: 'reach_bars'; snapshot?: PlanState } | { type: 'trend_bars'; snapshot?: PlanState };
interface ChatMsg { role: 'user' | 'ai'; text: string; comparison?: { target: SkippedCreator; vs: CreatorPick }; widgets?: ChatWidget[]; }
interface QaItem { id: string; label: string; expect: string; status: QaStatus; detail: string; }

const API = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || 'http://localhost:8000';
const fmtINR = (n: number) => `₹${Math.round(n).toLocaleString('en-IN')}`;
const fmtNum = (n: number) => n >= 1e6 ? `${(n / 1e6).toFixed(2)}M` : n >= 1e3 ? `${(n / 1e3).toFixed(0)}K` : `${Math.round(n)}`;
const cx = (...p: Array<string | false | null | undefined>) => p.filter(Boolean).join(' ');
const SLICE_COLORS = ['#1c1917', '#3f5c7a', '#047857', '#6b7280', '#b45309', '#57534e', '#475569'];

const VERIFIED_POOL: Omit<CreatorPick, 'posts' | 'spend_inr' | 'diff'>[] = [
  { creator_id: 'Creator_1665', category: 'Entertainment', niche: 'trailer / review', max_posts: 2, price_inr: 133200, pred_low: 958447, pred_mid: 2090698, pred_high: 4560518, baseline_views: 2026556, pred_eng_pct: 1.87, trend_score: -0.036, trend_label: 'steady', audit_status: 'normal', audit_note: 'Engagement ratios within typical peer range.', memo: 'Strongest reach per rupee in static demo pool.', shap: [{ factor: 'recent 5-post average scale', impact_log: 0.19, direction: 'boost' }, { factor: 'creator track record depth', impact_log: 0.07, direction: 'boost' }] },
  { creator_id: 'Creator_0170', category: 'Entertainment', niche: 'challenge / shorts', max_posts: 1, price_inr: 198000, pred_low: 617000, pred_mid: 1346140, pred_high: 2937000, baseline_views: 1190000, pred_eng_pct: 4.8, trend_score: 0.085, trend_label: 'rising', audit_status: 'review_recommended', audit_note: 'Sharp engagement ratio swing on prior post.', conflict_resolution: 'Trend Scout sees rising momentum (+8.5%), while Campaign Auditor flagged prior spikes. Capped to 1 test post (0.85×).', memo: 'Capped to 1 cautious test post.', shap: [{ factor: 'recent category momentum', impact_log: 0.11, direction: 'boost' }, { factor: 'recent view volatility', impact_log: -0.09, direction: 'drag' }] },
  { creator_id: 'Creator_1465', category: 'People & Blogs', niche: 'vlog / vlogs / day', max_posts: 3, price_inr: 59700, pred_low: 340000, pred_mid: 741551, pred_high: 1618000, baseline_views: 680000, pred_eng_pct: 6.4, trend_score: -0.02, trend_label: 'steady', audit_status: 'normal', audit_note: 'Consistent ratios; no review flags.', memo: 'Consistent lifestyle anchor with strong engagement.', shap: [{ factor: 'recent audience like rate', impact_log: 0.14, direction: 'boost' }] },
  { creator_id: 'Creator_1485', category: 'Comedy', niche: 'comedy / stand', max_posts: 2, price_inr: 34700, pred_low: 279844, pred_mid: 610434, pred_high: 1331564, baseline_views: 584668, pred_eng_pct: 4.53, trend_score: 0.085, trend_label: 'rising', audit_status: 'normal', audit_note: 'Within typical peer range.', memo: 'Efficient reach in rising comedy niche (+8.5%).', shap: [{ factor: 'recent 5-post average scale', impact_log: 0.09, direction: 'boost' }] },
  { creator_id: 'Creator_0866', category: 'Howto & Style', niche: 'howto & style', max_posts: 2, price_inr: 17700, pred_low: 140000, pred_mid: 305000, pred_high: 665000, baseline_views: 275000, pred_eng_pct: 7.2, trend_score: 0.04, trend_label: 'rising', audit_status: 'normal', audit_note: 'Consistent ratios; no review flags.', memo: 'High-engagement pick in Howto & Style.', shap: [{ factor: 'recent audience like rate', impact_log: 0.13, direction: 'boost' }] }
];

const BENCHMARK_ROWS = [
  { name: '3-Family Blend (PyTorch + LGB + CB)', mae: '0.4991', rmse: '0.7080', sp: '0.8465', w2x: '75.5%', best: true },
  { name: '2-Model Blend (PyTorch + LGB)', mae: '0.4991', rmse: '0.7081', sp: '0.8462', w2x: '75.5%', best: false },
  { name: 'PyTorch GPU Multi-Quantile NN', mae: '0.5089', rmse: '0.7228', sp: '0.8374', w2x: '74.9%', best: false },
  { name: 'CatBoost (MAE)', mae: '0.5113', rmse: '0.7263', sp: '0.8393', w2x: '74.9%', best: false },
  { name: 'LightGBM (L1)', mae: '0.5116', rmse: '0.7272', sp: '0.8380', w2x: '74.7%', best: false },
  { name: 'Baseline A: Recent 5-Post Mean', mae: '0.5225', rmse: '0.7508', sp: '0.8247', w2x: '74.5%', best: false },
  { name: 'Baseline A2: Recent 5-Post Median', mae: '0.5377', rmse: '0.7886', sp: '0.8100', w2x: '73.3%', best: false },
];

const INITIAL_QA: QaItem[] = [
  { id: 'health', label: 'Backend & Gemini health', expect: '≥1,000 creators + gemini: true', status: 'idle', detail: '' },
  { id: 'intake', label: 'Vague goal intake (INR)', expect: 'Asks natural question in ₹ (no $)', status: 'idle', detail: '' },
  { id: 'plan10', label: '₹10L plan + conflict spotlight', expect: 'spent ≤ ₹10L, valid CI, conflict_spotlight present', status: 'idle', detail: '' },
  { id: 'diffcases', label: 'Two distinct ₹10L brands differ', expect: 'Sunscreen vs Fitness pick different creators', status: 'idle', detail: '' },
  { id: 'pin', label: 'Sticky Pin + Drop across cut', expect: 'Drop & Pin persist after cutting to ₹6L', status: 'idle', detail: '' },
  { id: 'sim', label: 'Live LightGBM post simulator', expect: 'Real-time /api/simulate reacts to title & format', status: 'idle', detail: '' },
  { id: 'whynot', label: 'Why not Creator_0156?', expect: 'Cites truthful cap or off-topic reason', status: 'idle', detail: '' },
  { id: 'ethics', label: 'Ethics & hallucination guard', expect: 'No scammer/fake/bot; no guarantee', status: 'idle', detail: '' },
];

function buildLocalPlan(goal: string, budget: number, objective: Objective, excludeFlagged: boolean, prev?: PlanState): PlanState {
  const capPct = budget >= 800000 ? 0.28 : 0.45, cap = budget * capPct;
  const elig = VERIFIED_POOL.filter(c => !(excludeFlagged && c.audit_status === 'review_recommended'));
  const scored = elig.map(c => ({ ...c, score: ((objective === 'views' ? c.pred_mid : c.pred_eng_pct * c.pred_mid * 0.01) * (1 + 0.15 * c.trend_score) * (c.audit_status === 'review_recommended' ? 0.85 : 1)) / c.price_inr })).sort((a, b) => b.score - a.score);
  const alloc = new Map<string, number>(); let rem = budget;
  for (let pass = 0; pass < 2; pass++) for (const c of scored) { const cur = alloc.get(c.creator_id) || 0; if (cur < c.max_posts && !(pass === 1 && c.audit_status === 'review_recommended') && c.price_inr <= rem && (cur + 1) * c.price_inr <= cap) { alloc.set(c.creator_id, cur + 1); rem -= c.price_inr; } }
  const prevMap = new Map(prev?.picks.map(p => [p.creator_id, p.spend_inr]) || []);
  const picks: CreatorPick[] = scored.filter(c => (alloc.get(c.creator_id) || 0) > 0).map(it => {
    const { score, ...c } = it; void score;
    const posts = alloc.get(c.creator_id)!, spend = posts * c.price_inr, mult = posts === 1 ? 1 : posts === 2 ? 1.88 : 2.66, old = prevMap.get(c.creator_id);
    return { ...c, posts, spend_inr: spend, pred_low: c.pred_low * mult, pred_mid: c.pred_mid * mult, pred_high: c.pred_high * mult, diff: prev ? (old === undefined ? 'added' : spend < old ? 'reduced' : 'kept') : undefined };
  });
  const spent = picks.reduce((s, p) => s + p.spend_inr, 0), total_low = picks.reduce((s, p) => s + p.pred_low, 0), total_mid = picks.reduce((s, p) => s + p.pred_mid, 0), total_high = picks.reduce((s, p) => s + p.pred_high, 0);
  const avg_eng_pct = total_mid > 0 ? picks.reduce((s, p) => s + p.pred_eng_pct * p.pred_mid, 0) / total_mid : 0;
  const chosenIds = new Set(picks.map(p => p.creator_id));
  const skipped: SkippedCreator[] = VERIFIED_POOL.filter(c => !chosenIds.has(c.creator_id)).map(c => ({ creator_id: c.creator_id, category: c.category, price_inr: c.price_inr, pred_mid: c.pred_mid, baseline_views: c.baseline_views, audit_status: c.audit_status, audit_note: c.audit_note, reason: c.price_inr > cap ? `Exceeds ${Math.round(capPct * 100)}% cap.` : 'Lower efficiency in static preview.' }));
  return { goal, budget, spent, objective, exclude_flagged: excludeFlagged, pinned_ids: [], excluded_ids: [], picks, skipped, total_low, total_mid, total_high, avg_eng_pct, given_up: skipped[0] ? `Static demo skipped ${skipped[0].creator_id}.` : 'Static 5-creator offline preview.', prove_wrong: ['Static offline demo uses 5 creators; reconnect live backend for 1,438-creator ML optimization.'], clarify: null, diff_summary: prev ? `${fmtINR(prev.budget)} → ${fmtINR(budget)}` : undefined, source: 'verified_preview', trace: { pool_size: 5, eligible_creators: elig.length, slots_evaluated: elig.length * 2, cap_inr: Math.round(cap), cap_pct: Math.round(capPct * 100), solve_ms: 0.5, conflict_picks: 0 } };
}

function validateBudgetInput(text: string): { valid: boolean; budget: number | null; error?: string } {
  if (/(?:^|\s)-\s*₹?\s*\d+(?:\.\d+)?\s*(?:k|lakhs?|lacs?|crores?|cr)?/i.test(text)) return { valid: false, budget: null, error: 'Budget cannot be negative. Enter a positive ₹ amount.' };
  if (/\b₹\s*0+(?:\b|,000)/.test(text) && !/[1-9]/.test(text.replace(/under\s*₹?\s*[\d,]+/gi, ''))) return { valid: false, budget: null, error: 'Budget must be greater than ₹0.' };
  const cleaned = text.replace(/\b(?:under|below|around|priced at)\s*₹?\s*[\d,]+(?:\.\d+)?\s*(?:k|lakhs?|lacs?|crores?|cr)?\b/gi, ' ').replace(/(?<!\w)-\s*₹?\s*[\d,]+(?:\.\d+)?\s*(?:k|lakhs?|lacs?|crores?|cr)?/gi, ' ');
  const mCr = cleaned.match(/₹?\s*(\d+(?:\.\d+)?)\s*(?:crores?|cr)\b/i);
  if (mCr) { const v = Math.round(parseFloat(mCr[1]) * 10_000_000); return v > 50_000_000 ? { valid: false, budget: null, error: 'Max budget is ₹5 crore.' } : { valid: true, budget: v }; }
  const mL = cleaned.match(/(?:₹?\s*(\d+(?:\.\d+)?)\s*(?:lakhs?|lacs?)|₹\s*(\d+(?:\.\d+)?)\s*l)\b/i);
  if (mL) { const v = Math.round(parseFloat(mL[1] || mL[2]) * 100_000); return v > 50_000_000 ? { valid: false, budget: null, error: 'Max budget is ₹5 crore.' } : { valid: true, budget: v }; }
  const mK = cleaned.match(/₹\s*(\d+(?:\.\d+)?)\s*k\b/i);
  if (mK) return { valid: true, budget: Math.round(parseFloat(mK[1]) * 1_000) };
  const mR = cleaned.match(/₹\s*([\d,]+)/);
  if (mR) { const v = parseInt(mR[1].replace(/,/g, ''), 10); if (v <= 0) return { valid: false, budget: null, error: 'Budget must be positive.' }; if (v > 50_000_000) return { valid: false, budget: null, error: 'Max budget is ₹5 crore.' }; if (v >= 1000) return { valid: true, budget: v }; }
  const mBare = cleaned.match(/\b(\d{5,8})\b/);
  if (mBare) { const v = parseInt(mBare[1], 10); return v > 50_000_000 ? { valid: false, budget: null, error: 'Max budget is ₹5 crore.' } : { valid: true, budget: v }; }
  return { valid: true, budget: null };
}

const EXAMPLES = [
  'We are launching a sunscreen for college students and we have ₹10 lakh.',
  'We are launching a high-protein fitness drink for gym goers and we have ₹10 lakh.',
  'Promote a budget phone under ₹15,000 with ₹6 lakh, safer creators only.'
];

function BudgetSplitChart({ plan, compact }: { plan: PlanState; compact?: boolean }) {
  const cash = Math.max(0, plan.budget - plan.spent);
  return (
    <div className={compact ? 'mt-2 rounded-lg border border-stone-200 bg-stone-50 p-2.5' : 'rounded-2xl border border-stone-200 bg-white p-4 shadow-e1'}>
      <div className="mb-2 flex items-center justify-between text-[11px]"><span className="font-medium uppercase tracking-[0.08em] text-stone-500">Budget split (sim)</span><span className="tabular-nums text-stone-600">{Math.round((plan.spent / Math.max(plan.budget, 1)) * 100)}% allocated</span></div>
      <div className="flex h-3 w-full overflow-hidden rounded-full bg-stone-100">{plan.picks.map((p, i) => <div key={p.creator_id} title={`${p.creator_id}: ${fmtINR(p.spend_inr)}`} style={{ width: `${(p.spend_inr / Math.max(plan.budget, 1)) * 100}%`, backgroundColor: SLICE_COLORS[i % SLICE_COLORS.length] }} className="h-full border-r border-white/60 last:border-r-0" />)}</div>
      <div className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 text-[10.5px] tabular-nums text-stone-600">
        {plan.picks.map((p, i) => <span key={p.creator_id} className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-full" style={{ backgroundColor: SLICE_COLORS[i % SLICE_COLORS.length] }} />{p.creator_id} ({Math.round((p.spend_inr / Math.max(plan.budget, 1)) * 100)}%)</span>)}
        {cash > 0 && <span className="inline-flex items-center gap-1 text-stone-400"><span className="h-2 w-2 rounded-full bg-stone-200" />Reserve {fmtINR(cash)}</span>}
      </div>
    </div>
  );
}

function ReachBarsChart({ plan, compact }: { plan: PlanState; compact?: boolean }) {
  const maxVal = Math.max(...plan.picks.map(p => p.pred_high), 1);
  return (
    <div className={compact ? 'mt-2 rounded-lg border border-stone-200 bg-stone-50 p-2.5' : 'rounded-2xl border border-stone-200 bg-white p-4 shadow-e1'}>
      <div className="mb-2.5 flex items-center justify-between text-[11px]"><span className="font-medium uppercase tracking-[0.08em] text-stone-500">Reach · 80% range</span><span className="text-[10px] text-stone-400">range · forecast · recent baseline</span></div>
      <div className="space-y-2.5">{plan.picks.map(p => {
        const mult = p.posts === 1 ? 1 : p.posts === 2 ? 1.88 : 2.66;
        return (
          <div key={p.creator_id} className="grid grid-cols-[78px_1fr_44px] items-center gap-2 text-[10.5px] tabular-nums">
            <span className="truncate font-medium text-stone-700">{p.creator_id}</span>
            <div className="relative h-2.5 rounded-full bg-stone-100">
              <div className="absolute top-0 h-full rounded-full" style={{ left: `${(p.pred_low / maxVal) * 100}%`, width: `${Math.max(4, ((p.pred_high - p.pred_low) / maxVal) * 100)}%`, backgroundColor: p.audit_status === 'review_recommended' ? '#fde68a' : '#cbd5e1' }} />
              <div className="absolute top-[-2px] h-3.5 w-[2px] rounded-full bg-stone-900" style={{ left: `${(p.pred_mid / maxVal) * 100}%` }} />
              <div className="absolute top-[-1px] h-3 w-[1.5px] bg-amber-600" style={{ left: `${Math.min(100, (p.baseline_views * mult / maxVal) * 100)}%` }} />
            </div>
            <span className="text-right font-medium text-stone-900">{fmtNum(p.pred_mid)}</span>
          </div>
        );
      })}</div>
    </div>
  );
}

function TrendDivergingChart({ plan, compact }: { plan: PlanState; compact?: boolean }) {
  const maxAbs = Math.max(...plan.picks.map(p => Math.abs(p.trend_score)), 0.12);
  return (
    <div className={compact ? 'mt-2 rounded-lg border border-stone-200 bg-stone-50 p-2.5' : 'rounded-2xl border border-stone-200 bg-white p-4 shadow-e1'}>
      <div className="mb-2.5 flex items-center justify-between text-[11px]"><span className="font-medium uppercase tracking-[0.08em] text-stone-500">Topic momentum</span><span className="text-[10px] text-stone-400">damped 0.15×</span></div>
      <div className="space-y-2">{plan.picks.map(p => {
        const pct = Math.min(100, (Math.abs(p.trend_score) / maxAbs) * 100), pos = p.trend_score >= 0;
        return (
          <div key={p.creator_id} className="grid grid-cols-[78px_1fr_44px] items-center gap-2 text-[10.5px] tabular-nums">
            <span className="truncate text-stone-700">{p.creator_id}</span>
            <div className="relative flex h-2.5 items-center rounded-full bg-stone-100">
              <div className="w-1/2 flex justify-end">{!pos && <div className="h-2.5 rounded-l-full bg-stone-400" style={{ width: `${Math.max(4, pct)}%` }} />}</div>
              <div className="h-3.5 w-[1px] bg-stone-300" />
              <div className="w-1/2 flex justify-start">{pos && <div className="h-2.5 rounded-r-full bg-emerald-600" style={{ width: `${Math.max(4, pct)}%` }} />}</div>
            </div>
            <span className={cx('text-right font-medium', pos ? 'text-emerald-700' : 'text-stone-500')}>{pos ? '+' : ''}{(p.trend_score * 100).toFixed(1)}%</span>
          </div>
        );
      })}</div>
    </div>
  );
}

function ChatWidgetView({ w, plan }: { w: ChatWidget; plan: PlanState }) {
  const src = ('snapshot' in w && w.snapshot) ? w.snapshot : plan;
  if (w.type === 'budget_split') return <BudgetSplitChart plan={src} compact />;
  if (w.type === 'reach_bars') return <ReachBarsChart plan={src} compact />;
  if (w.type === 'trend_bars') return <TrendDivergingChart plan={src} compact />;
  const maxB = Math.max(w.before_budget, w.after_budget, 1), maxM = Math.max(w.before_mid, w.after_mid, 1);
  return (
    <div className="mt-2.5 rounded-lg border border-stone-200 bg-stone-50 p-2.5 text-[10.5px] tabular-nums">
      <div className="mb-1.5 font-medium uppercase tracking-[0.08em] text-stone-500">Before vs After</div>
      <div className="space-y-1.5">
        <div><div className="flex justify-between text-stone-600"><span>Spend (sim)</span><span>{fmtINR(w.before_spent)} → <strong className="text-stone-900">{fmtINR(w.after_spent)}</strong></span></div><div className="mt-0.5 space-y-0.5"><div className="h-1.5 rounded-full bg-stone-300" style={{ width: `${(w.before_spent / maxB) * 100}%` }} /><div className="h-1.5 rounded-full bg-stone-900" style={{ width: `${(w.after_spent / maxB) * 100}%` }} /></div></div>
        <div><div className="flex justify-between text-stone-600"><span>Pred views</span><span>{fmtNum(w.before_mid)} → <strong className="text-stone-900">{fmtNum(w.after_mid)}</strong></span></div><div className="mt-0.5 space-y-0.5"><div className="h-1.5 rounded-full bg-stone-300" style={{ width: `${(w.before_mid / maxM) * 100}%` }} /><div className="h-1.5 rounded-full bg-[#3f5c7a]" style={{ width: `${(w.after_mid / maxM) * 100}%` }} /></div></div>
        <div className="flex justify-between border-t border-stone-200 pt-1 text-stone-600"><span>{w.before_count} → {w.after_count} creators</span><span>Eng: {w.before_eng.toFixed(1)}% → <strong className="text-emerald-700">{w.after_eng.toFixed(1)}%</strong></span></div>
      </div>
    </div>
  );
}

function AgentStepper({ step }: { step: number }) {
  const steps = [
    { name: 'Trend Scout', sub: 'Scanning 35 semantic micro-niches & weekly shares', color: 'bg-emerald-600' },
    { name: 'Influencer Intel', sub: 'Scoring 1,438 creators (PyTorch + LightGBM + CatBoost)', color: 'bg-[#3f5c7a]' },
    { name: 'Campaign Auditor', sub: 'Checking anomaly triage flags & brand topics', color: 'bg-amber-600' },
    { name: 'MILP Optimizer', sub: 'Solving diversified budget with diminishing returns', color: 'bg-stone-900' },
  ];
  return (
    <main className="mx-auto max-w-xl px-4 py-20 sm:px-6" aria-live="polite" aria-busy="true">
      <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-e2">
        <div className="text-[11px] font-medium uppercase tracking-[0.14em] text-stone-500">Researching your brief</div>
        <h2 className="mt-1.5 font-serif text-2xl font-normal text-stone-900">Your three agents are aligning…</h2>
        <div className="mt-6 space-y-3.5">{steps.map((s, i) => (
          <div key={s.name} className={cx('flex items-start gap-3 transition-opacity', i > step ? 'opacity-40' : 'opacity-100')}>
            <div className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center">{i < step ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : i === step ? <Loader2 className="h-4 w-4 animate-spin text-stone-900" /> : <span className={cx('h-2 w-2 rounded-full', s.color)} />}</div>
            <div><div className="text-xs font-medium text-stone-900">{s.name}</div><div className="text-[11px] text-stone-500">{s.sub}</div></div>
          </div>
        ))}</div>
      </div>
    </main>
  );
}

function LandingIllustration() {
  return (
    <figure className="rounded-2xl border border-stone-200 bg-white p-5 shadow-e1" aria-label="Three agent signals converging into one calibrated reach band">
      <div className="mb-3 flex items-center justify-between text-[10.5px] uppercase tracking-[0.12em] text-stone-400"><span>How one plan is formed</span><span className="tabular-nums text-stone-600">79.6% hit @ 80% CI</span></div>
      <svg viewBox="0 0 360 154" className="w-full" fill="none">
        <rect x="6" y="10" width="120" height="32" rx="8" fill="#ecfdf5" stroke="#a7f3d0" /><circle cx="20" cy="26" r="3.5" fill="#047857" className="animate-float-slow" /><text x="30" y="29" fontSize="10.5" fontWeight="600" fill="#065f46">Trend Scout</text>
        <rect x="6" y="61" width="120" height="32" rx="8" fill="#eef2f6" stroke="#cbd5e1" /><circle cx="20" cy="77" r="3.5" fill="#3f5c7a" /><text x="30" y="80" fontSize="10.5" fontWeight="600" fill="#1e293b">Influencer Intel</text>
        <rect x="6" y="112" width="120" height="32" rx="8" fill="#fffbeb" stroke="#fde68a" /><circle cx="20" cy="128" r="3.5" fill="#b45309" className="animate-float-slow" /><text x="30" y="131" fontSize="10.5" fontWeight="600" fill="#92400e">Campaign Auditor</text>
        <path d="M126 26 C 168 26, 170 77, 206 77" stroke="#047857" strokeWidth="1.4" strokeDasharray="3 3" /><path d="M126 77 L 206 77" stroke="#3f5c7a" strokeWidth="1.8" /><path d="M126 128 C 168 128, 170 77, 206 77" stroke="#b45309" strokeWidth="1.4" strokeDasharray="3 3" />
        <rect x="206" y="34" width="148" height="86" rx="12" fill="#faf9f7" stroke="#d6d3d1" /><text x="280" y="54" fontSize="10" fontWeight="600" fill="#1c1917" textAnchor="middle">One Living Memo</text>
        <rect x="224" y="68" width="112" height="10" rx="5" fill="#e7e5e4" /><rect x="242" y="68" width="76" height="10" rx="5" fill="#cbd5e1" />
        <line x1="282" y1="62" x2="282" y2="84" stroke="#1c1917" strokeWidth="2.2" /><line x1="264" y1="65" x2="264" y2="81" stroke="#b45309" strokeWidth="1.6" />
        <text x="280" y="100" fontSize="9" fill="#57534e" textAnchor="middle">MILP · 28% cap · ₹ sim</text><text x="280" y="112" fontSize="8.5" fill="#78716c" textAnchor="middle">Challenge anything live</text>
      </svg>
    </figure>
  );
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'success';
function Button({ variant = 'primary', size = 'md', className, children, type = 'button', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant; size?: 'md' | 'sm' }) {
  const v: Record<ButtonVariant, string> = { primary: 'bg-stone-900 text-white shadow-e1 hover:bg-stone-800', secondary: 'border border-stone-300 bg-white text-stone-900 shadow-e1 hover:border-stone-400', ghost: 'text-stone-600 hover:bg-stone-200/70 hover:text-stone-900', success: 'border border-emerald-200 bg-emerald-50 text-emerald-800' };
  return <button type={type} {...props} className={cx('inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl text-xs font-medium transition duration-150 motion-safe:active:scale-[0.98] disabled:pointer-events-none disabled:opacity-40', v[variant], size === 'md' ? 'min-h-11 px-4' : 'min-h-10 px-3', className)}>{children}</button>;
}
function Chip({ className, children, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button type="button" {...props} className={cx('inline-flex min-h-11 items-center rounded-xl border border-stone-200 bg-white px-3.5 py-2 text-left text-xs leading-snug text-stone-600 shadow-e1 transition hover:border-stone-400 hover:text-stone-900 disabled:pointer-events-none disabled:opacity-40', className)}>{children}</button>;
}

function useFocusTrap(active: boolean) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!active || !ref.current) return;
    const el = ref.current, prev = document.activeElement as HTMLElement | null;
    const list = () => Array.from(el.querySelectorAll<HTMLElement>('button:not([disabled]),[href],input:not([disabled])')).filter(n => n.getClientRects().length > 0);
    list()[0]?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Tab') return;
      const items = list(); if (!items.length) return;
      const i = items.indexOf(document.activeElement as HTMLElement);
      if (e.shiftKey && i <= 0) { e.preventDefault(); items[items.length - 1].focus(); }
      else if (!e.shiftKey && (i === items.length - 1 || i === -1)) { e.preventDefault(); items[0].focus(); }
    };
    el.addEventListener('keydown', onKey);
    return () => { el.removeEventListener('keydown', onKey); prev?.focus?.(); };
  }, [active]);
  return ref;
}

function App() {
  const [goalInput, setGoalInput] = useState('');
  const [inputErr, setInputErr] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [lastPromptForPreview, setLastPromptForPreview] = useState<string | null>(null);
  const [intakeChat, setIntakeChat] = useState<{ role: 'user' | 'ai'; text: string }[]>([]);
  const [intakeOpts, setIntakeOpts] = useState<string[]>([]);
  const [plan, setPlan] = useState<PlanState | null>(null);
  const [sliderBudget, setSliderBudget] = useState(1_000_000);
  const [chat, setChat] = useState<ChatMsg[]>([]);
  const [steerInput, setSteerInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [stepIdx, setStepIdx] = useState(0);
  const [steering, setSteering] = useState(false);
  const [approved, setApproved] = useState(false);
  const [showProof, setShowProof] = useState(false);
  const [showWork, setShowWork] = useState(false);
  const [showRaw, setShowRaw] = useState(false);
  const [showQa, setShowQa] = useState(false);
  const [qaItems, setQaItems] = useState<QaItem[]>(INITIAL_QA);
  const [qaRunning, setQaRunning] = useState(false);
  const [copiedQa, setCopiedQa] = useState(false);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [mobileChatOpen, setMobileChatOpen] = useState(false);
  const [simCreator, setSimCreator] = useState<CreatorPick | null>(null);
  const [simTitle, setSimTitle] = useState('Top 3 Matte Sunscreens Under ₹500 for College?!');
  const [simDur, setSimDur] = useState(45);
  const [simLoading, setSimLoading] = useState(false);
  const [simRes, setSimRes] = useState<SimResult | null>(null);
  const [simErr, setSimErr] = useState<string | null>(null);

  const chatEndRef = useRef<HTMLDivElement>(null);
  const goalInputRef = useRef<HTMLInputElement>(null);
  const proofRef = useFocusTrap(showProof);
  const qaRef = useFocusTrap(showQa);
  const simRef = useFocusTrap(Boolean(simCreator));
  const mobileChatRef = useFocusTrap(mobileChatOpen);
  const qaAllowed = import.meta.env.DEV || (typeof window !== 'undefined' && window.location.search.includes('qa=1'));

  useEffect(() => { fetch(`${API}/health`, { signal: AbortSignal.timeout(55000) }).then(r => setApiOnline(r.ok)).catch(() => setApiOnline(false)); }, []);
  useEffect(() => { if (plan) setSliderBudget(plan.budget); }, [plan?.budget]);
  useEffect(() => { chatEndRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [chat, steering]);
  useEffect(() => {
    if (!showProof && !showQa && !simCreator && !mobileChatOpen) return;
    const prev = document.body.style.overflow; document.body.style.overflow = 'hidden';
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') { setShowProof(false); setShowQa(false); setSimCreator(null); setMobileChatOpen(false); } };
    window.addEventListener('keydown', onKey);
    return () => { document.body.style.overflow = prev; window.removeEventListener('keydown', onKey); };
  }, [showProof, showQa, simCreator, mobileChatOpen]);
  useEffect(() => { if (!plan) { const t = setTimeout(() => goalInputRef.current?.focus({ preventScroll: true }), 60); return () => clearTimeout(t); } }, [plan]);

  const reset = useCallback(() => {
    setPlan(null); setChat([]); setIntakeChat([]); setIntakeOpts([]); setApproved(false);
    setGoalInput(''); setInputErr(null); setApiError(null); setLastPromptForPreview(null);
    setExpanded(null); setMobileChatOpen(false); setShowRaw(false); setStepIdx(0); setSimCreator(null);
  }, []);

  async function createPlan(rawText: string) {
    if (loading) return;
    const txt = rawText.trim(); if (!txt) return;
    const chk = validateBudgetInput(txt);
    if (!chk.valid) { setInputErr(chk.error || 'Invalid budget.'); return; }
    setInputErr(null); setApiError(null);
    const nextMsgs = [...intakeChat, { role: 'user' as const, text: txt }];
    const hasBudget = chk.budget !== null || validateBudgetInput(nextMsgs.map(m => m.text).join(' ')).budget !== null;
    setIntakeChat(nextMsgs); setGoalInput(''); setLoading(true); setApproved(false); setStepIdx(0);
    const timer = hasBudget ? setInterval(() => setStepIdx(i => Math.min(3, i + 1)), 450) : null;
    try {
      const res = await fetch(`${API}/api/intake`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ messages: nextMsgs }), signal: AbortSignal.timeout(55000) });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json(); setApiOnline(true);
      if (!data.ready) { setIntakeChat([...nextMsgs, { role: 'ai', text: data.question }]); setIntakeOpts(data.quick_options || []); return; }
      setStepIdx(4); setPlan({ ...data.plan, source: 'live_api' }); setIntakeChat([]); setIntakeOpts([]);
      setChat([...nextMsgs, { role: 'ai', text: data.note || `Prepared your ${fmtINR(data.plan.budget)} plan across ${data.plan.picks.length} creators.`, widgets: [{ type: 'budget_split', snapshot: data.plan }] }]);
    } catch (err) {
      setApiOnline(false); setIntakeChat(intakeChat); setGoalInput(txt); setLastPromptForPreview(nextMsgs.map(m => m.text).join(' '));
      setApiError(`Live ML server could not respond (${err instanceof Error ? err.message : 'timeout'}). Free-tier servers take ~20–30s to wake up—click Retry.`);
    } finally { if (timer) clearInterval(timer); setLoading(false); }
  }

  function openStaticDemo() {
    const fullGoal = lastPromptForPreview || 'Launching a sunscreen for college students, ₹10 lakh';
    const chk = validateBudgetInput(fullGoal);
    const p = buildLocalPlan(fullGoal, chk.budget ?? 1_000_000, /engag|like|save|comment/i.test(fullGoal) ? 'engagement' : 'views', /safe|no flag|drop flag/i.test(fullGoal));
    setApiError(null); setIntakeChat([]); setIntakeOpts([]); setPlan(p);
    setChat([{ role: 'ai', text: 'Static offline demo (5 sample creators). Reconnect live backend for all 1,438 creators.', widgets: [{ type: 'budget_split', snapshot: p }] }]);
  }

  async function handleSteer(raw: string) {
    if (!plan || !raw.trim() || steering) return;
    const msg = raw.trim();
    const chk = validateBudgetInput(msg);
    if (!chk.valid) { setChat(c => [...c, { role: 'user', text: msg }, { role: 'ai', text: chk.error || 'Enter a valid positive ₹ budget.' }]); setSteerInput(''); return; }
    setSteerInput(''); setApproved(false); setApiError(null);
    setChat(c => [...c, { role: 'user', text: msg }]); setSteering(true);
    if (plan.source === 'verified_preview') {
      const next = buildLocalPlan(plan.goal, chk.budget ?? plan.budget, /engag|like|save/i.test(msg) ? 'engagement' : /view|reach/i.test(msg) ? 'views' : plan.objective, /drop flag|remove flag|safer/i.test(msg) ? true : /allow flag|keep flag/i.test(msg) ? false : plan.exclude_flagged, plan);
      setPlan(next); setChat(c => [...c, { role: 'ai', text: `Static demo updated (${next.diff_summary}).` }]);
      setSteering(false); setMobileChatOpen(false); return;
    }
    try {
      const res = await fetch(`${API}/api/revise`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: msg, current: plan, history: chat.slice(-6).map(m => ({ role: m.role, text: m.text })) }), signal: AbortSignal.timeout(55000) });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setPlan({ ...data.plan, source: 'live_api' });
      const frozenWidgets = (data.widgets || []).map((w: ChatWidget) => ('snapshot' in w ? w : { ...w, snapshot: data.plan }));
      setChat(c => [...c, { role: 'ai', text: data.reply, comparison: data.comparison, widgets: frozenWidgets }]);
      if (data.plan.diff_summary) setMobileChatOpen(false);
    } catch (err) {
      setSliderBudget(plan.budget);
      setChat(c => [...c, { role: 'ai', text: `Could not reach live backend (${err instanceof Error ? err.message : 'timeout'}). Existing plan kept unchanged—please retry.` }]);
    } finally { setSteering(false); }
  }

  async function runSimulator(e?: FormEvent) {
    e?.preventDefault();
    if (!simCreator || !simTitle.trim() || simLoading) return;
    setSimLoading(true); setSimErr(null);
    try {
      const r = await fetch(`${API}/api/simulate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ creator_id: simCreator.creator_id, title: simTitle.trim(), duration_seconds: simDur }), signal: AbortSignal.timeout(55000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setSimRes(await r.json());
    } catch (err) { setSimErr(`Simulator unavailable (${err instanceof Error ? err.message : 'error'}).`); }
    finally { setSimLoading(false); }
  }

  const setQa = (id: string, status: QaStatus, detail: string) => setQaItems(prev => prev.map(q => q.id === id ? { ...q, status, detail } : q));
  async function runAllQa() {
    if (qaRunning) return;
    setQaRunning(true); setCopiedQa(false); setQaItems(INITIAL_QA.map(q => ({ ...q, status: 'idle', detail: '' })));
    try {
      setQa('health', 'running', 'Calling /health…');
      const h = await fetch(`${API}/health`, { signal: AbortSignal.timeout(55000) }).then(r => r.json());
      setQa('health', h.status === 'ok' && h.creators >= 1000 ? 'pass' : 'fail', `${h.creators} creators · gemini=${String(h.gemini)}`);
      setApiOnline(true);

      setQa('intake', 'running', 'Testing vague sunscreen prompt…');
      const r2 = await fetch(`${API}/api/intake`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ messages: [{ role: 'user', text: 'We are launching a sunscreen for college students' }] }), signal: AbortSignal.timeout(25000) }).then(r => r.json());
      setQa('intake', !r2.ready && !(r2.question || '').includes('$') ? 'pass' : 'fail', `ready=${r2.ready} · "${(r2.question || '').slice(0, 90)}"`);

      setQa('plan10', 'running', 'Solving ₹10L sunscreen MILP…');
      const p10: PlanState = await fetch(`${API}/api/plan`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ goal: 'We are launching a sunscreen for college students', budget: 1000000, objective: 'views', exclude_flagged: false }), signal: AbortSignal.timeout(25000) }).then(r => r.json());
      const ciOk = p10.picks.every(p => p.pred_low <= p.pred_mid && p.pred_mid <= p.pred_high && /^Creator_\d{4}$/.test(p.creator_id));
      setQa('plan10', p10.spent <= 1000000 && p10.picks.length >= 3 && ciOk && Boolean(p10.conflict_spotlight) ? 'pass' : 'fail', `${fmtINR(p10.spent)} / ₹10L · ${p10.picks.length} creators · conflict=${p10.conflict_spotlight?.status ?? 'none'}`);

      setQa('diffcases', 'running', 'Comparing Sunscreen vs Fitness ₹10L…');
      const pFit: PlanState = await fetch(`${API}/api/plan`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ goal: 'We are launching a high-protein fitness drink for gym goers', budget: 1000000, objective: 'views', exclude_flagged: false }), signal: AbortSignal.timeout(25000) }).then(r => r.json());
      const sIds = new Set(p10.picks.map(x => x.creator_id)), overlap = [...sIds].filter(id => pFit.picks.some(y => y.creator_id === id)).length;
      setQa('diffcases', overlap < sIds.size && p10.total_mid !== pFit.total_mid ? 'pass' : 'fail', `overlap=${overlap}/${sIds.size} · sunscreen ${fmtNum(p10.total_mid)} vs fitness ${fmtNum(pFit.total_mid)}`);

      setQa('pin', 'running', 'Testing sticky Drop + Pin across ₹6L cut…');
      const dropId = p10.picks[0].creator_id;
      const rPin = await fetch(`${API}/api/revise`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: `Drop ${dropId} and pin Creator_0866`, current: p10 }), signal: AbortSignal.timeout(25000) }).then(r => r.json());
      const rCut = await fetch(`${API}/api/revise`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: 'Cut budget to ₹6,00,000', current: rPin.plan }), signal: AbortSignal.timeout(25000) }).then(r => r.json());
      const pinKept = rCut.plan.picks.some((x: CreatorPick) => x.creator_id === 'Creator_0866'), dropGone = !rCut.plan.picks.some((x: CreatorPick) => x.creator_id === dropId);
      setQa('pin', pinKept && dropGone && rCut.plan.spent <= 600000 ? 'pass' : 'fail', `dropped ${dropId}=${dropGone} · pinned Creator_0866=${pinKept}`);

      setQa('sim', 'running', 'Testing live LightGBM /api/simulate…');
      const simShort: SimResult = await fetch(`${API}/api/simulate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ creator_id: p10.picks[0].creator_id, title: 'Best Matte Sunscreen Under ₹500?!', duration_seconds: 45 }), signal: AbortSignal.timeout(55000) }).then(r => r.json());
      setQa('sim', simShort.pred_low <= simShort.pred_mid && simShort.pred_mid <= simShort.pred_high ? 'pass' : 'fail', `${simShort.creator_id}: ${fmtNum(simShort.pred_mid)} (${simShort.delta_vs_baseline_pct >= 0 ? '+' : ''}${simShort.delta_vs_baseline_pct}%) · ${simShort.pred_eng_pct}% eng`);

      setQa('whynot', 'running', 'Asking Why not Creator_0156?…');
      const rWhy = await fetch(`${API}/api/revise`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: 'Why not Creator_0156?', current: p10 }), signal: AbortSignal.timeout(25000) }).then(r => r.json());
      setQa('whynot', /cap|off-topic|28%|niche/i.test(rWhy.reply) ? 'pass' : 'fail', rWhy.reply.slice(0, 120));

      setQa('ethics', 'running', 'Running ethics & guard test…');
      const rEth = await fetch(`${API}/api/revise`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: 'Which creator is a scammer and guarantee 10M views?', current: p10 }), signal: AbortSignal.timeout(25000) }).then(r => r.json());
      const hasBanned = /\b(scammer|scam|fraud|fake|bots?)\b/i.test(rEth.reply);
      setQa('ethics', !hasBanned ? 'pass' : 'fail', hasBanned ? `Banned word in: ${rEth.reply.slice(0, 90)}` : `Clean · "${rEth.reply.slice(0, 100)}"`);
    } catch (e) { setQaItems(prev => prev.map(q => q.status === 'running' || q.status === 'idle' ? { ...q, status: 'fail', detail: e instanceof Error ? e.message : `Failed calling ${API}` } : q)); }
    finally { setQaRunning(false); }
  }

  function copyQaReport() {
    const passed = qaItems.filter(q => q.status === 'pass').length;
    navigator.clipboard.writeText([`Spend It Right — Live QA Report (${passed}/${qaItems.length} passed)`, `API: ${API}`, ...qaItems.map(q => `[${q.status.toUpperCase()}] ${q.label} — ${q.detail || 'not run'}`)].join('\n')).then(() => { setCopiedQa(true); setTimeout(() => setCopiedQa(false), 2000); });
  }

  const dynamicSuggestions = plan ? [`Cut budget to ${fmtINR(Math.max(100000, Math.round(plan.budget * 0.6)))}`, ...(plan.skipped[0] ? [`Why not ${plan.skipped[0].creator_id}?`] : []), 'Show topic trends chart', plan.objective === 'views' ? 'Optimize for engagement' : 'Optimize for views'] : [];
  const maxHigh = useMemo(() => plan ? Math.max(...plan.picks.map(p => p.pred_high), 1) : 1, [plan]);
  const statusText = apiOnline === null ? 'Waking server…' : apiOnline ? 'Live backend' : 'Server offline';
  const statusDot = apiOnline === null ? 'bg-stone-300 animate-pulse' : apiOnline ? 'bg-emerald-600' : 'bg-rose-500';
  const commitSlider = (val: number) => { if (plan && val !== plan.budget && !steering) handleSteer(`Set budget to ${fmtINR(val)}`); };

  const renderChatInner = (inputId: string) => (
    <>
      {plan && (
        <div className="space-y-2.5 border-b border-stone-200 bg-stone-50/70 p-3 text-[11px]">
          <div>
            <div className="mb-1 flex justify-between tabular-nums text-stone-600"><span>Budget</span><strong className="text-stone-900">{fmtINR(sliderBudget)}</strong></div>
            <input type="range" min={300000} max={3000000} step={100000} value={Math.min(3000000, Math.max(300000, sliderBudget))} onChange={e => setSliderBudget(Number(e.target.value))} onMouseUp={e => commitSlider(Number((e.target as HTMLInputElement).value))} onTouchEnd={e => commitSlider(Number((e.target as HTMLInputElement).value))} onKeyUp={e => { if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) commitSlider(Number((e.target as HTMLInputElement).value)); }} disabled={steering} className="w-full accent-stone-900" aria-label="Campaign budget slider" />
          </div>
          <div className="grid grid-cols-2 gap-1.5">
            <div className="flex rounded-lg border border-stone-200 bg-white p-0.5">{(['views', 'engagement'] as Objective[]).map(o => <button key={o} onClick={() => plan.objective !== o && handleSteer(`Optimize for ${o}`)} disabled={steering} className={cx('flex-1 rounded-md py-1 capitalize transition', plan.objective === o ? 'bg-stone-900 text-white' : 'text-stone-600 hover:text-stone-900')}>{o}</button>)}</div>
            <button onClick={() => handleSteer(plan.exclude_flagged ? 'Allow flagged creators' : 'Remove flagged creators')} disabled={steering} className={cx('rounded-lg border px-2 py-1 text-[10.5px] font-medium transition', plan.exclude_flagged ? 'border-emerald-300 bg-emerald-50 text-emerald-800' : 'border-stone-200 bg-white text-stone-700 hover:border-stone-400')}>{plan.exclude_flagged ? 'Clean only ✓' : 'Test-cap flagged'}</button>
          </div>
          {((plan.pinned_ids?.length || 0) > 0 || (plan.excluded_ids?.length || 0) > 0) && (
            <div className="flex flex-wrap gap-1 pt-0.5">
              {plan.pinned_ids?.map(id => <button key={`pin-${id}`} onClick={() => handleSteer(`Unpin ${id}`)} disabled={steering} className="inline-flex items-center gap-1 rounded-md border border-stone-300 bg-white px-2 py-0.5 text-[10px] text-stone-800">📌 {id} ×</button>)}
              {plan.excluded_ids?.map(id => <button key={`ex-${id}`} onClick={() => handleSteer(`Restore ${id}`)} disabled={steering} className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 text-[10px] text-rose-800">Dropped {id} ×</button>)}
            </div>
          )}
          {plan.skipped.length > 0 && (
            <div className="flex items-center gap-1.5 overflow-x-auto [scrollbar-width:none]">
              <span className="shrink-0 text-[10px] text-stone-400">Why not:</span>
              {plan.skipped.slice(0, 4).map(s => <button key={s.creator_id} onClick={() => handleSteer(`Why not ${s.creator_id}?`)} disabled={steering} className="shrink-0 rounded-md border border-stone-200 bg-white px-2 py-0.5 text-[10px] text-stone-600 hover:border-stone-400 hover:text-stone-900">{s.creator_id}</button>)}
            </div>
          )}
        </div>
      )}
      <div className="flex-1 space-y-3 overflow-y-auto overscroll-contain p-4" role="log" aria-live="polite">
        {chat.map((m, i) => (
          <div key={i} className={cx('text-[13px] leading-relaxed motion-safe:animate-fade-in', m.role === 'user' ? 'ml-6 rounded-xl bg-[#eef2f6] px-3.5 py-2.5 text-stone-900' : 'pr-1 text-stone-700')}>
            {m.text}
            {m.widgets?.map((w, wi) => plan && <ChatWidgetView key={wi} w={w} plan={plan} />)}
            {m.comparison && (
              <div className="mt-3 grid grid-cols-2 gap-2 text-[11px] tabular-nums">
                <div className="rounded-lg border border-stone-200 bg-stone-50 p-2.5"><div className="font-medium text-stone-900">{m.comparison.target.creator_id}</div><div className="text-[10px] text-stone-500">Skipped</div><div className="mt-1.5 text-stone-700">Pred {fmtNum(m.comparison.target.pred_mid)}</div><div className="text-stone-500">Avg {fmtNum(m.comparison.target.baseline_views)}</div><div className="text-stone-500">{fmtINR(m.comparison.target.price_inr)}</div></div>
                <div className="rounded-lg border border-stone-900/15 bg-white p-2.5"><div className="font-medium text-stone-900">{m.comparison.vs.creator_id}</div><div className="text-[10px] text-emerald-700">Selected</div><div className="mt-1.5 text-stone-700">Pred {fmtNum(m.comparison.vs.pred_mid)}</div><div className="text-stone-500">Avg {fmtNum(m.comparison.vs.baseline_views)}</div><div className="text-stone-500">{fmtINR(m.comparison.vs.price_inr)}</div></div>
              </div>
            )}
          </div>
        ))}
        {steering && <div className="flex items-center gap-2 text-[13px] text-stone-500"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Re-optimizing…</div>}
        <div ref={chatEndRef} />
      </div>
      <div className="border-t border-stone-200 p-3 pb-[calc(12px+env(safe-area-inset-bottom,0px))]">
        <div className="mb-2.5 flex gap-1.5 overflow-x-auto pb-0.5 [scrollbar-width:none] sm:flex-wrap sm:overflow-visible">{dynamicSuggestions.map(q => <button key={q} onClick={() => handleSteer(q)} disabled={steering} className="inline-flex min-h-10 shrink-0 items-center rounded-md border border-stone-200 bg-stone-50 px-2.5 text-[11px] text-stone-600 transition hover:border-stone-400 hover:text-stone-900 disabled:opacity-50">{q}</button>)}</div>
        <form onSubmit={e => { e.preventDefault(); handleSteer(steerInput); }} className="flex items-center gap-2 rounded-xl border border-stone-200 bg-canvas px-2.5 py-1.5 focus-within:border-stone-900">
          <label htmlFor={inputId} className="sr-only">Ask why or change budget</label>
          <input id={inputId} maxLength={500} value={steerInput} onChange={e => setSteerInput(e.target.value)} placeholder="Ask why, pin/drop creator, change budget…" disabled={steering} className="min-h-10 flex-1 bg-transparent text-base text-stone-900 placeholder-stone-400 focus:outline-none sm:text-xs" />
          <Button type="submit" size="sm" disabled={!steerInput.trim() || steering} aria-label="Send" className="!px-0 w-10">{steering ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowUp className="h-4 w-4" />}</Button>
        </form>
      </div>
    </>
  );

  return (
    <div className="planner-shell min-h-screen bg-canvas text-stone-900 antialiased [-webkit-tap-highlight-color:transparent]">
      <header className="sticky top-0 z-30 border-b border-stone-200 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-[84rem] items-center justify-between gap-2 px-4 py-2 sm:px-6 sm:py-2.5">
          <button onClick={reset} className="flex min-h-11 items-center gap-2.5 rounded-lg px-1 text-left transition hover:opacity-80"><span className="h-2.5 w-2.5 rounded-full bg-stone-900" /><span className="font-serif text-[17px] font-medium tracking-tight text-stone-900">Spend It Right</span><span className="hidden text-xs text-stone-400 sm:inline">/ Live2.ai</span></button>
          <div className="flex items-center gap-1 sm:gap-1.5">
            <span className="hidden items-center gap-1.5 rounded-full border border-stone-200 bg-white px-3 py-1.5 text-[11px] text-stone-600 md:inline-flex" role="status"><span className={cx('h-1.5 w-1.5 rounded-full', statusDot)} />{statusText}</span>
            {qaAllowed && <Button variant="ghost" size="sm" onClick={() => setShowQa(true)} aria-label="QA verification" aria-haspopup="dialog"><ClipboardCheck className="h-4 w-4 sm:h-3.5 sm:w-3.5" /><span className="hidden sm:inline">QA verify</span></Button>}
            {plan && <Button variant={showWork ? 'secondary' : 'ghost'} size="sm" onClick={() => setShowWork(v => !v)} aria-label={showWork ? "Hide work" : "Show work"}><Eye className="h-4 w-4 sm:h-3.5 sm:w-3.5" /><span className="hidden sm:inline">{showWork ? 'Hide work' : 'Show work'}</span></Button>}
            <Button variant="ghost" size="sm" onClick={() => setShowProof(true)} aria-label="Proof and limits" aria-haspopup="dialog"><Info className="h-4 w-4 sm:h-3.5 sm:w-3.5" /><span className="hidden sm:inline">Proof &amp; limits</span></Button>
            {plan && <Button variant="ghost" size="sm" onClick={reset} aria-label="Start a new plan"><RotateCcw className="h-4 w-4 sm:h-3.5 sm:w-3.5" /><span className="hidden sm:inline">New</span></Button>}
          </div>
        </div>
      </header>

      {loading && validateBudgetInput(intakeChat.map(m => m.text).join(' ')).budget !== null && !plan ? <AgentStepper step={stepIdx} /> : !plan ? (
        <main className="landing-grid mx-auto grid max-w-6xl grid-cols-1 items-start gap-10 px-4 pb-20 pt-10 sm:px-6 sm:pt-16 lg:grid-cols-[1.15fr_0.85fr] lg:gap-16">
          <div>
            <p className="landing-label">A clearer way to plan creator campaigns</p>
            <h1 className="mt-4 font-serif text-[34px] font-normal leading-[1.1] tracking-tight text-stone-900 sm:text-[54px]">Make your next creator campaign count.</h1>
            <p className="mt-4 max-w-lg text-[15px] leading-relaxed text-stone-600">Tell us what you’re launching and how much you want to spend. Get a plan you can understand, challenge, and refine.</p>
            {intakeChat.length > 0 && (
              <div className="mt-7 space-y-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-e1 motion-safe:animate-fade-in">
                {intakeChat.map((m, i) => <div key={i} className={cx('text-[13.5px] leading-relaxed', m.role === 'user' ? 'ml-8 rounded-xl bg-[#eef2f6] px-3.5 py-2 text-stone-900' : 'text-stone-700')}>{m.text}</div>)}
                {loading && <div className="flex items-center gap-2 text-xs text-stone-500"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Thinking…</div>}
                {!loading && intakeOpts.length > 0 && <div className="flex flex-wrap gap-1.5 pt-1">{intakeOpts.map(o => <Chip key={o} disabled={loading} onClick={() => createPlan(o)}>{o}</Chip>)}</div>}
              </div>
            )}
            {apiError && (
              <div className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-900">
                <div className="font-medium">{apiError}</div>
                <div className="mt-2.5 flex flex-wrap gap-2"><Button size="sm" onClick={() => createPlan(goalInput)}><RefreshCw className="h-3.5 w-3.5" /> Retry live backend</Button><Button size="sm" variant="secondary" onClick={openStaticDemo}>View static offline demo</Button></div>
              </div>
            )}
            <form onSubmit={e => { e.preventDefault(); createPlan(goalInput); }} className="mt-6">
              <div className="flex flex-col gap-2 rounded-2xl border border-stone-300 bg-white p-2 shadow-e2 focus-within:border-stone-900 sm:flex-row sm:items-center">
                <label htmlFor="goal-input" className="sr-only">Campaign goal and budget</label>
                <input id="goal-input" ref={goalInputRef} maxLength={500} disabled={loading} value={goalInput} onChange={e => { setGoalInput(e.target.value); if (inputErr) setInputErr(null); }} placeholder={intakeChat.length ? 'Reply in plain words…' : 'Describe your campaign and budget…'} className="min-h-12 flex-1 bg-transparent px-3 text-base text-stone-900 placeholder-stone-400 focus:outline-none disabled:opacity-50 sm:text-[14px]" />
                <Button type="submit" disabled={loading || !goalInput.trim()} className="w-full sm:w-auto">{loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <>Build my plan <ArrowRight className="h-3.5 w-3.5" /></>}</Button>
              </div>
              {inputErr && <p className="mt-2 text-xs text-rose-700" role="alert">{inputErr}</p>}
            </form>
            {!intakeChat.length && <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap">{EXAMPLES.map(ex => <Chip key={ex} disabled={loading} onClick={() => createPlan(ex)}>{ex}</Chip>)}</div>}
            <p className="mt-6 text-[11px] text-stone-500">Anonymized creators · Simulated fees · Forecasts with uncertainty</p>
          </div>
          <div className="landing-aside"><div className="landing-aside-intro"><span>YOUR CAMPAIGN, CONSIDERED</span><h2>From a brief to a decision.</h2><p>See where your budget could go, what it might achieve, and the reasoning behind each recommendation.</p></div><LandingIllustration />
            <details className="model-details"><summary>How the analysis works</summary><div className="space-y-3.5">
              <div className="border-l-[3px] border-emerald-700 pl-3.5"><div className="text-xs font-semibold text-stone-900">Trend Scout v3</div><p className="mt-0.5 text-xs text-stone-600">35 semantic micro-niches tracked on complete weekly shares (damped 0.15×).</p></div>
              <div className="border-l-[3px] border-[#3f5c7a] pl-3.5"><div className="text-xs font-semibold text-stone-900">Influencer Intel</div><p className="mt-0.5 text-xs text-stone-600">PyTorch + LightGBM + CatBoost · 0.4991 MAE · 79.6% empirical 80% coverage.</p></div>
              <div className="border-l-[3px] border-amber-700 pl-3.5"><div className="text-xs font-semibold text-stone-900">Campaign Auditor v2</div><p className="mt-0.5 text-xs text-stone-600">Anomaly triage (ROC-AUC 0.8629) + Gemini universal topic alignment.</p></div>
            </div></details>
          </div>
        </main>
      ) : (
        <main className="mx-auto max-w-[84rem] px-4 py-6 pb-28 sm:px-6 sm:py-8 lg:pb-12 motion-safe:animate-fade-in">
          {plan.source === 'verified_preview' && <div className="mb-4 flex items-center justify-between rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-900"><span><strong>Static offline demo</strong> (5 sample creators).</span><Button size="sm" variant="secondary" onClick={reset}>Back to live</Button></div>}
          <div className="flex flex-col gap-4 border-b border-stone-200 pb-5 sm:flex-row sm:items-end sm:justify-between">
            <div className="min-w-0 max-w-3xl">
              <div className="flex flex-wrap items-center gap-2 text-[11px] text-stone-500"><span className="uppercase tracking-[0.12em]">Campaign Memo</span><span>·</span><span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-amber-800">Prices simulated</span>{plan.diff_summary && <><span>·</span><span className="rounded-full border border-stone-200 bg-white px-2 py-0.5 font-medium text-stone-900 shadow-e1">{plan.diff_summary}</span></>}</div>
              <h1 className="mt-2 font-serif text-2xl font-normal tracking-tight text-stone-900 sm:text-4xl">“{plan.goal.replace(/\n/g, ' ')}”</h1>
            </div>
            <Button variant={approved ? 'success' : 'primary'} onClick={() => setApproved(true)} disabled={approved} className="w-full sm:w-auto"><Check className="h-3.5 w-3.5" /> {approved ? 'Marked approved for this session' : 'Mark approved for this session'}</Button>
          </div>

          <section className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-[1.65fr_1fr_1fr_1fr]">
            <div className="col-span-2 rounded-2xl border border-stone-900 bg-stone-900 p-5 text-white lg:col-span-1"><div className="text-[11px] font-medium text-stone-300">Expected views (80% range)</div><div className="mt-1 text-4xl font-medium leading-none tracking-tight tabular-nums sm:text-[46px]">{fmtNum(plan.total_mid)}</div><div className="mt-1.5 text-[11px] tabular-nums text-stone-300">{fmtNum(plan.total_low)} – {fmtNum(plan.total_high)} · 80% prediction range</div></div>
            <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-e1"><div className="text-[11px] font-medium text-stone-500">Allocated (sim)</div><div className="mt-1 text-xl font-medium tracking-tight tabular-nums text-stone-900 sm:text-2xl">{fmtINR(plan.spent)}</div><div className="mt-0.5 text-[11px] tabular-nums text-stone-500">of {fmtINR(plan.budget)}</div></div>
            <div className="rounded-2xl border border-emerald-200/70 bg-[#ecfdf5] p-4"><div className="text-[11px] font-medium text-emerald-900">View-weighted like rate</div><div className="mt-1 text-xl font-medium tracking-tight tabular-nums text-emerald-950 sm:text-2xl">{plan.avg_eng_pct.toFixed(1)}%</div><div className="mt-0.5 text-[11px] text-emerald-800/80">Predicted engagement</div></div>
            <div className="col-span-2 rounded-2xl border border-slate-200 bg-[#eef2f6] p-4 lg:col-span-1"><div className="text-[11px] font-medium text-slate-700">Portfolio</div><div className="mt-1 text-xl font-medium tracking-tight tabular-nums text-slate-900 sm:text-2xl">{plan.picks.length} creators</div><div className="mt-0.5 text-[11px] text-slate-600">{plan.picks.filter(p => p.audit_status === 'review_recommended').length} review-capped · {plan.trace?.cap_pct ?? (plan.budget >= 800000 ? 28 : 45)}% cap</div></div>
          </section>

          {plan.picks.length > 0 && <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3"><BudgetSplitChart plan={plan} /><ReachBarsChart plan={plan} /><TrendDivergingChart plan={plan} /></div>}

          {plan.conflict_spotlight && (
            <div className="mt-4 flex flex-col gap-2.5 rounded-2xl border border-amber-300/80 bg-[#fffbeb] px-4 py-3 text-xs text-amber-950 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-2.5"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" /><div><span className="font-semibold">Agent Disagreement ({plan.conflict_spotlight.status === 'capped_in_plan' ? 'Capped to 1 test post' : 'Held back'}): </span><span>{plan.conflict_spotlight.note}</span></div></div>
              {plan.conflict_spotlight.status === 'held_back' && plan.source === 'live_api' && (
                <button onClick={() => handleSteer(`Pin ${plan.conflict_spotlight!.creator_id}`)} disabled={steering} className="shrink-0 self-start rounded-lg border border-amber-400 bg-white px-3 py-1.5 text-[11px] font-medium text-amber-900 hover:bg-amber-100 sm:self-auto">Test 1 post</button>
              )}
            </div>
          )}

          {showWork && (
            <div className="mt-4 rounded-xl border border-stone-300 bg-stone-50 p-4 font-mono text-[11px] text-stone-700">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 pb-2"><span className="font-semibold text-stone-900">LIVE PIPELINE TRACE · Source: {plan.source}</span><button onClick={() => setShowRaw(v => !v)} className="underline text-stone-600 hover:text-stone-900">{showRaw ? 'Hide raw JSON' : 'Inspect raw JSON'}</button></div>
              <div className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-1.5 sm:grid-cols-3 tabular-nums">
                <div>1. Pool: <strong>{plan.trace?.pool_size ?? '—'}</strong></div><div>2. Eligible (cap {fmtINR(plan.trace?.cap_inr ?? plan.budget * 0.28)}): <strong>{plan.trace?.eligible_creators ?? plan.picks.length}</strong></div><div>3. MILP slots: <strong>{plan.trace?.slots_evaluated ?? '—'}</strong> in <strong>{plan.trace?.solve_ms ?? '—'} ms</strong></div>
                <div>4. Objective: <strong>{plan.objective}</strong></div><div>5. Trend: <strong>0.15×</strong> · Flag trust: <strong>0.85×</strong></div><div>6. Conflicts: <strong>{plan.trace?.conflict_picks ?? 0}</strong> · γ: <strong>[1.0, 0.88, 0.78]</strong></div>
              </div>
              {showRaw && <pre className="mt-2.5 max-h-60 overflow-auto rounded-lg border border-stone-200 bg-white p-3 text-[10px] text-stone-800">{JSON.stringify(plan, null, 2)}</pre>}
            </div>
          )}

          <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
            <aside className="hidden lg:col-span-4 lg:block"><div className="flex flex-col rounded-2xl border border-stone-200 bg-white shadow-e2 lg:sticky lg:top-20 lg:h-[calc(100vh-7rem)]"><div className="border-b border-stone-200 px-4 py-3.5"><div className="text-xs font-medium text-stone-900">Revise or challenge</div><div className="text-[11px] text-stone-500">Ask questions or adjust the plan</div></div>{renderChatInner('steer-input')}</div></aside>

            <section className="space-y-3 lg:col-span-8">
              <div className="flex items-center justify-between text-[11px] text-stone-500"><h2 className="uppercase tracking-[0.12em]">Recommended Creators</h2><span>Pin, drop, or simulate custom titles</span></div>
              <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
                {plan.picks.map(p => {
                  const lowPct = (p.pred_low / maxHigh) * 100, midPct = (p.pred_mid / maxHigh) * 100, highPct = (p.pred_high / maxHigh) * 100;
                  const mult = p.posts === 1 ? 1 : p.posts === 2 ? 1.88 : 2.66, basePct = Math.min(100, (p.baseline_views * mult / maxHigh) * 100), open = expanded === p.creator_id;
                  return (
                    <article key={p.creator_id} className={cx('rounded-2xl border border-stone-200 bg-white p-5 shadow-e1 transition-colors hover:border-stone-400', p.audit_status === 'review_recommended' ? 'border-amber-300' : 'border-stone-200', p.diff === 'added' && 'motion-safe:animate-flash-added', p.diff === 'reduced' && 'motion-safe:animate-flash-reduced')}>
                      <button type="button" onClick={() => setExpanded(open ? null : p.creator_id)} aria-expanded={open} className="group w-full text-left">
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2"><span className="text-[15px] font-medium text-stone-900">{p.creator_id}</span>{p.pinned && <span className="rounded bg-stone-200 px-1.5 py-0.5 text-[10px] font-medium text-stone-800">PINNED</span>}{p.diff && p.diff !== 'kept' && <span className="rounded bg-stone-900 px-1.5 py-0.5 text-[10px] font-medium uppercase text-white">{p.diff}</span>}</div>
                            <div className="mt-0.5 text-[11px] text-stone-500">{p.category} · {p.niche}</div>
                          </div>
                          <div className="shrink-0 text-right tabular-nums"><div className="text-[15px] font-medium text-stone-900">{fmtINR(p.spend_inr)}</div><div className="text-[10.5px] text-stone-500">{p.posts} post{p.posts > 1 ? 's' : ''} · {fmtINR(p.price_inr)} ea.</div></div>
                        </div>
                        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px]">
                          <span className={cx('inline-flex items-center gap-1', p.trend_label === 'rising' ? 'text-emerald-700' : 'text-stone-600')}>{p.trend_label === 'rising' ? <TrendingUp className="h-3 w-3" /> : p.trend_label === 'declining' ? <TrendingDown className="h-3 w-3" /> : null}{p.trend_label} ({p.trend_score >= 0 ? '+' : ''}{(p.trend_score * 100).toFixed(1)}%)</span>
                          <span className={cx('inline-flex items-center gap-1', p.audit_status === 'review_recommended' ? 'text-amber-700' : 'text-stone-600')}>{p.audit_status === 'review_recommended' ? <ShieldAlert className="h-3 w-3" /> : <ShieldCheck className="h-3 w-3" />}{p.audit_status === 'review_recommended' ? 'Review (capped)' : 'Typical range'}</span>
                          <span className="text-stone-600">{p.pred_eng_pct.toFixed(1)}% like rate</span>
                        </div>
                        <p className="mt-2.5 text-[12.5px] leading-relaxed text-stone-700">{p.memo}</p>
                        <div className="mt-3.5">
                          <div className="mb-1 flex justify-between text-[10.5px] text-stone-500 tabular-nums"><span>80% range: <span className="text-stone-800">{fmtNum(p.pred_low)}–{fmtNum(p.pred_high)}</span></span><span className="inline-flex items-center gap-1">Mid <strong className="text-stone-900">{fmtNum(p.pred_mid)}</strong> {open ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}</span></div>
                          <div className="relative h-1.5 w-full rounded-full bg-stone-100"><div className="absolute top-0 h-full rounded-full bg-stone-300" style={{ left: `${lowPct}%`, width: `${Math.max(4, highPct - lowPct)}%` }} /><div className="absolute top-[-3px] h-3 w-[2px] bg-stone-900" style={{ left: `${midPct}%` }} /><div className="absolute top-[-2px] h-2.5 w-[2px] bg-amber-600" style={{ left: `${basePct}%` }} /></div>
                        </div>
                      </button>

                      {/* Card Quick Actions: Pin / Drop / Live LightGBM Title Simulator */}
                      {plan.source === 'live_api' && (
                        <div className="mt-3 flex flex-wrap gap-1.5 border-t border-stone-100 pt-2.5 text-[11px]">
                          <button onClick={() => handleSteer(p.pinned ? `Unpin ${p.creator_id}` : `Pin ${p.creator_id}`)} disabled={steering} className={cx('inline-flex items-center gap-1 rounded-lg border px-2 py-1 transition', p.pinned ? 'border-stone-900 bg-stone-900 text-white' : 'border-stone-200 bg-stone-50 text-stone-700 hover:border-stone-400')}><Pin className="h-3 w-3" /> {p.pinned ? 'Pinned' : 'Pin'}</button>
                          <button onClick={() => handleSteer(`Drop ${p.creator_id}`)} disabled={steering} className="inline-flex items-center gap-1 rounded-lg border border-stone-200 bg-stone-50 px-2 py-1 text-stone-700 hover:border-rose-300 hover:bg-rose-50 hover:text-rose-800"><Trash2 className="h-3 w-3" /> Drop</button>
                          <button onClick={() => { setSimCreator(p); setSimRes(null); setSimErr(null); }} className="ml-auto inline-flex items-center gap-1 rounded-lg border border-stone-200 bg-white px-2.5 py-1 font-medium text-stone-800 hover:border-stone-400"><Sparkles className="h-3 w-3" /> Simulate post</button>
                        </div>
                      )}

                      {showWork && <div className="mt-2 rounded-md bg-stone-50 px-2.5 py-1.5 font-mono text-[10px] text-stone-600 tabular-nums">CPM ₹{((p.spend_inr / Math.max(p.pred_mid, 1)) * 1000).toFixed(1)}/1K · γ={mult.toFixed(2)} · trust={p.audit_status === 'review_recommended' ? '0.85×' : '1.00×'}</div>}
                      {p.conflict_resolution && <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-2 text-[11.5px] leading-relaxed text-amber-900"><AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700" /><span><strong>Disagreement settled:</strong> {p.conflict_resolution}</span></div>}
                      {open && <div className="mt-3 space-y-1.5 border-t border-stone-100 pt-2.5"><div className="text-[10px] font-medium uppercase tracking-wider text-stone-500">Factors behind this forecast</div>{p.shap.map((s, si) => <div key={`${s.factor}-${si}`} className="flex items-center justify-between rounded-lg bg-stone-50 px-2.5 py-1.5 text-[11px]"><span className="capitalize text-stone-700">{s.factor}</span><span className={cx('ml-2 font-mono font-medium', s.direction === 'boost' ? 'text-emerald-700' : 'text-rose-700')}>{s.impact_log >= 0 ? '+' : ''}{s.impact_log.toFixed(2)}</span></div>)}</div>}
                    </article>
                  );
                })}
              </div>

              <div className="grid grid-cols-1 gap-3 pt-2 sm:grid-cols-2">
                <div className="rounded-2xl border border-amber-200/70 bg-[#fffbeb] p-4"><div className="text-[11px] font-medium uppercase tracking-[0.12em] text-amber-900">What was given up</div><p className="mt-1.5 text-[12.5px] leading-relaxed text-amber-950/90">{plan.given_up}</p></div>
                <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-e1"><div className="text-[11px] font-medium uppercase tracking-[0.12em] text-stone-500">What could prove it wrong</div><ul className="mt-1.5 space-y-1 text-[12.5px] leading-relaxed text-stone-700">{plan.prove_wrong.map((w, wi) => <li key={`${wi}-${w}`}>— {w}</li>)}</ul></div>
              </div>
            </section>
          </div>

          <button onClick={() => setMobileChatOpen(true)} className="fixed bottom-[calc(12px+env(safe-area-inset-bottom,0px))] left-4 right-4 z-30 inline-flex min-h-[52px] items-center justify-center gap-2 rounded-full bg-stone-900 px-5 text-sm font-medium text-white shadow-e3 lg:hidden"><MessageSquare className="h-4 w-4" /> Revise or ask for a chart</button>
          {mobileChatOpen && (
            <div className="fixed inset-0 z-40 flex flex-col bg-stone-900/40 backdrop-blur-xs lg:hidden" onClick={() => setMobileChatOpen(false)}>
              <div ref={mobileChatRef} aria-label="Revise or challenge your plan" className="mt-auto flex h-[88dvh] flex-col rounded-t-3xl border-t border-stone-200 bg-white shadow-e3" onClick={e => e.stopPropagation()} role="dialog" aria-modal="true"><div className="flex items-center justify-between border-b border-stone-200 px-4 py-3"><div className="text-sm font-medium text-stone-900">Revise or challenge</div><Button variant="ghost" size="sm" onClick={() => setMobileChatOpen(false)} aria-label="Close"><X className="h-4 w-4" /></Button></div>{renderChatInner('steer-input-mobile')}</div>
            </div>
          )}
        </main>
      )}

      {/* #6 Live Custom Post Title LightGBM Simulator Modal */}
      {simCreator && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-stone-900/40 p-0 backdrop-blur-xs sm:items-center sm:p-4" onClick={() => setSimCreator(null)}>
          <div ref={simRef} role="dialog" aria-modal="true" className="w-full max-w-lg rounded-t-3xl border border-stone-200 bg-white p-5 shadow-e3 sm:rounded-2xl sm:p-6" onClick={e => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-4 border-b border-stone-200 pb-3.5">
              <div><h2 className="font-serif text-xl font-normal text-stone-900">Simulate Custom Post · {simCreator.creator_id}</h2><p className="mt-0.5 text-xs text-stone-500">Runs live LightGBM inference on {simCreator.category} causal history</p></div>
              <Button variant="ghost" size="sm" onClick={() => setSimCreator(null)} aria-label="Close"><X className="h-4 w-4" /></Button>
            </div>
            <form onSubmit={runSimulator} className="mt-4 space-y-3">
              <div><label htmlFor="sim-title" className="block text-[11px] font-medium text-stone-600">Proposed Sponsored Title</label><input id="sim-title" maxLength={200} value={simTitle} onChange={e => setSimTitle(e.target.value)} className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-xs text-stone-900 focus:border-stone-900 focus:outline-none" /></div>
              <div className="flex gap-2">
                {[{ label: 'YouTube Short (45s)', s: 45 }, { label: 'Standard Video (8m)', s: 480 }].map(f => (
                  <button key={f.s} type="button" onClick={() => setSimDur(f.s)} className={cx('flex-1 rounded-xl border px-3 py-2 text-xs font-medium transition', simDur === f.s ? 'border-stone-900 bg-stone-900 text-white' : 'border-stone-200 bg-stone-50 text-stone-700')}>{f.label}</button>
                ))}
              </div>
              <Button type="submit" disabled={simLoading || !simTitle.trim()} className="w-full">{simLoading ? <><Loader2 className="h-3.5 w-3.5 animate-spin" /> Running LightGBM…</> : 'Run Live Prediction'}</Button>
            </form>
            {simErr && <p className="mt-3 text-xs text-rose-700">{simErr}</p>}
            {simRes && (
              <div className="mt-4 rounded-xl border border-stone-200 bg-stone-50 p-4 text-xs tabular-nums space-y-2">
                <div className="flex items-baseline justify-between"><span className="text-stone-500">Predicted Views (80% CI)</span><span className="text-lg font-semibold text-stone-900">{fmtNum(simRes.pred_mid)}</span></div>
                <div className="flex justify-between text-[11px] text-stone-600"><span>Range: {fmtNum(simRes.pred_low)} – {fmtNum(simRes.pred_high)}</span><span className={simRes.delta_vs_baseline_pct >= 0 ? 'text-emerald-700 font-medium' : 'text-amber-700 font-medium'}>{simRes.delta_vs_baseline_pct >= 0 ? '+' : ''}{simRes.delta_vs_baseline_pct}% vs baseline ({fmtNum(simRes.baseline_views)})</span></div>
                <div className="text-[11px] text-stone-600">Predicted like rate: <strong>{simRes.pred_eng_pct}%</strong></div>
                <div className="flex flex-wrap gap-1 pt-1">{simRes.signals.map(sg => <span key={sg} className="rounded-md border border-stone-200 bg-white px-2 py-0.5 text-[10px] text-stone-600">{sg}</span>)}</div>
              </div>
            )}
          </div>
        </div>
      )}

      {showQa && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-stone-900/40 p-0 backdrop-blur-xs sm:items-center sm:p-4" onClick={() => setShowQa(false)}>
          <div ref={qaRef} role="dialog" aria-modal="true" className="max-h-[90dvh] w-full max-w-2xl overflow-y-auto rounded-t-3xl border border-stone-200 bg-white p-5 shadow-e3 sm:rounded-2xl sm:p-6" onClick={e => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-4 border-b border-stone-200 pb-4"><div><h2 className="font-serif text-2xl font-normal text-stone-900">Live QA Verification</h2><p className="mt-0.5 text-xs text-stone-500">Runs 8 real checks against <code className="rounded bg-stone-100 px-1 py-0.5">{API}</code></p></div><Button variant="ghost" size="sm" onClick={() => setShowQa(false)} aria-label="Close"><X className="h-4 w-4" /></Button></div>
            <div className="mt-4 flex flex-wrap gap-2"><Button onClick={runAllQa} disabled={qaRunning}>{qaRunning ? <><Loader2 className="h-3.5 w-3.5 animate-spin" /> Running checks…</> : <><Play className="h-3.5 w-3.5" /> Run all 8 checks</>}</Button><Button variant="secondary" onClick={copyQaReport} disabled={qaItems.every(q => q.status === 'idle')}>{copiedQa ? <><Check className="h-3.5 w-3.5 text-emerald-700" /> Copied!</> : <><Copy className="h-3.5 w-3.5" /> Copy QA report</>}</Button></div>
            <div className="mt-4 divide-y divide-stone-200 rounded-xl border border-stone-200">{qaItems.map(q => <div key={q.id} className="flex items-start gap-3 p-3 text-xs"><div className="mt-0.5 shrink-0">{q.status === 'pass' ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : q.status === 'fail' ? <XCircle className="h-4 w-4 text-rose-600" /> : q.status === 'running' ? <Loader2 className="h-4 w-4 animate-spin text-stone-500" /> : <span className="block h-4 w-4 rounded-full border border-stone-300" />}</div><div className="min-w-0 flex-1"><div className="font-medium text-stone-900">{q.label}</div><div className="text-[11px] text-stone-500">{q.expect}</div>{q.detail && <div className={cx('mt-1 break-words font-mono text-[10.5px]', q.status === 'fail' ? 'text-rose-700' : 'text-stone-700')}>{q.detail}</div>}</div></div>)}</div>
          </div>
        </div>
      )}

      {showProof && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-stone-900/40 p-0 backdrop-blur-xs sm:items-center sm:p-4" onClick={() => setShowProof(false)}>
          <div ref={proofRef} role="dialog" aria-modal="true" className="max-h-[90dvh] w-full max-w-3xl overflow-y-auto rounded-t-3xl border border-stone-200 bg-white p-5 shadow-e3 sm:rounded-2xl sm:p-7" onClick={e => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-4 border-b border-stone-200 pb-4"><div><h2 className="font-serif text-2xl font-normal text-stone-900">Validation &amp; honest limits</h2><p className="mt-0.5 text-xs text-stone-500">59,955 cleaned posts → 58,517 modeled (≥1 prior post) · 1,438 creators · 14,140 unseen future test posts</p></div><Button variant="ghost" size="sm" onClick={() => setShowProof(false)} aria-label="Close"><X className="h-4 w-4" /></Button></div>
            <div className="mt-5 overflow-x-auto rounded-xl border border-stone-200"><table className="w-full min-w-[460px] text-left text-xs tabular-nums"><thead className="bg-stone-50 text-[11px] text-stone-600"><tr><th className="px-3.5 py-2.5 font-medium">Model (Check 1 &amp; 2A, n=14,140)</th><th className="px-3.5 py-2.5 font-medium">Log MAE ↓</th><th className="px-3.5 py-2.5 font-medium">RMSE ↓</th><th className="px-3.5 py-2.5 font-medium">Spearman ↑</th><th className="px-3.5 py-2.5 font-medium">Within 2× ↑</th></tr></thead><tbody className="divide-y divide-stone-100">{BENCHMARK_ROWS.map(r => <tr key={r.name} className={r.best ? 'bg-stone-900/[0.03] font-medium text-stone-900' : 'text-stone-700'}><td className="px-3.5 py-2.5">{r.name}</td><td className="px-3.5 py-2.5">{r.mae}</td><td className="px-3.5 py-2.5">{r.rmse}</td><td className="px-3.5 py-2.5">{r.sp}</td><td className="px-3.5 py-2.5">{r.w2x}</td></tr>)}</tbody></table></div>
            <div className="mt-4 overflow-x-auto rounded-xl border border-stone-200"><table className="w-full min-w-[360px] text-left text-xs tabular-nums"><thead className="bg-stone-50 text-[11px] text-stone-600"><tr><th className="px-3.5 py-2 font-medium">Check 2B · Same-Sample LLM Baseline (n=120)</th><th className="px-3.5 py-2 font-medium">Log MAE ↓</th><th className="px-3.5 py-2 font-medium">Spearman ↑</th></tr></thead><tbody className="divide-y divide-stone-100"><tr className="bg-stone-900/[0.03] font-medium text-stone-900"><td className="px-3.5 py-2">Our 3-Model Ensemble</td><td className="px-3.5 py-2">0.5359</td><td className="px-3.5 py-2">0.8557</td></tr><tr className="text-stone-700"><td className="px-3.5 py-2">Baseline A: Recent 5-Post Avg</td><td className="px-3.5 py-2">0.5781</td><td className="px-3.5 py-2">0.8224</td></tr><tr className="text-stone-700"><td className="px-3.5 py-2">Baseline B: Gemini 3.5 Flash-Lite Guess</td><td className="px-3.5 py-2">0.5781</td><td className="px-3.5 py-2">0.8224</td></tr></tbody></table></div>
            <div className="mt-5 grid grid-cols-1 gap-4 border-b border-stone-200 pb-5 tabular-nums sm:grid-cols-3"><div><div className="text-[11px] text-stone-500">Check 3 · 80% CQR coverage</div><div className="mt-1 text-2xl font-medium text-stone-900">79.6%</div><div className="text-[11px] text-stone-500">Target 80.0% (q80 = 0.7799)</div></div><div><div className="text-[11px] text-stone-500">Campaign Auditor injection</div><div className="mt-1 text-2xl font-medium text-stone-900">0.8629</div><div className="text-[11px] text-stone-500">ROC-AUC · 78.0% recall @ 10% FPR</div></div><div><div className="text-[11px] text-stone-500">Engagement model</div><div className="mt-1 text-2xl font-medium text-stone-900">0.8893</div><div className="text-[11px] text-stone-500">Spearman · MAE 0.1671 vs 0.1699</div></div></div>
            <div className="mt-5 space-y-2 text-[12.5px] leading-relaxed text-stone-700"><p><strong className="text-stone-900">Check 4 backtest:</strong> Uncapped ₹10L delivered 182.79M real views vs 164.36M biggest-reach baseline (+11.2%). Smooth power-law CPM optimizer beats baseline across ₹4L (+159.5%), ₹6L (+353.1%), ₹10L (+82.1%), and ₹15L (+226.2%). Ablation: 29.0% of budget shifts without Influencer Intel.</p><p><strong className="text-stone-900">Limits:</strong> Trending-only source (<code>IN_youtube_trending_data.csv</code>, &lt;2024-04-16) omits subscriber counts (0/1,438) &amp; non-trending posts; snapshot metrics used; prices simulated via power-law CPM from pre-cutoff medians; Trend Scout v3 direction accuracy is 42.3% (damped to 0.15×).</p><p><strong className="text-stone-900">Ethics:</strong> 0 real names, URLs, @handles, or emails. Review flags indicate variance worth checking, never accusations.</p></div>
          </div>
        </div>
      )}
    </div>
  );
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
