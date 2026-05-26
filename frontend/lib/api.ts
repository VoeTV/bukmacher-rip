/**
 * Cienki klient REST do backendu FastAPI.
 *
 * Wszystkie funkcje fetchują z `NEXT_PUBLIC_API_URL` (default localhost:8000).
 * W produkcji ustaw na URL backendu (Render/Fly.io). Cache wyłączony - dane
 * zmieniają się dynamicznie, polegamy na revalidate per page.
 */

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export type ConfidenceLevel = {
  value: number;
  label: "HIGH" | "MEDIUM" | "LOW";
};

export type MatchSummary = {
  id: number;
  sport: string;
  league: string;
  home_team: string;
  away_team: string;
  kickoff: string;
  finished: boolean;
  home_score: number | null;
  away_score: number | null;
};

export type Tip = {
  id: number | null;
  match: MatchSummary;
  selection: string;
  probability: number;
  confidence: ConfidenceLevel;
  avg_odds: number;
  best_odds: number;
  expected_value: number;
  suggested_stake_pct: number;
};

export type ScoreBreakdown = {
  probability: number;
  expected_value: number;
  market_consensus: number;
  kelly_stake: number;
  n_bookmakers: number;
  composite: number;
};

export type WeeklyTip = Tip & {
  rank: number;
  score: ScoreBreakdown;
};

export type TipDetail = Tip & {
  rationale: Record<string, number | string>;
  created_at: string | null;
  settled: boolean;
  won: boolean | null;
};

export type CouponLeg = {
  match: MatchSummary;
  selection: string;
  probability: number;
  best_odds: number;
  expected_value: number;
};

export type Coupon = {
  legs: CouponLeg[];
  combined_probability: number;
  combined_odds: number;
  expected_value: number;
  suggested_stake_pct: number;
  suggested_stake_amount: number;
  horizon_days: number;
  generated_at: string;
};

export type BacktestPoint = {
  date: string;
  bankroll: number;
  cumulative_profit: number;
  tip_id: number;
  won: boolean;
};

export type Backtest = {
  starting_bankroll: number;
  ending_bankroll: number;
  total_tips: number;
  won: number;
  lost: number;
  hit_rate: number;
  roi_percent: number;
  profit: number;
  max_drawdown_percent: number;
  history: BacktestPoint[];
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let detail = "";
    try {
      const body = await res.json();
      detail = body?.detail ?? JSON.stringify(body);
    } catch {
      detail = await res.text();
    }
    throw new Error(`API ${res.status}: ${detail}`);
  }
  return res.json();
}

export const api = {
  health: () => request<{ status: string; version: string }>("/api/health"),
  tipsToday: (maxSingles = 5) =>
    request<Tip[]>(`/api/tips/today?max_singles=${maxSingles}`),
  tipsAll: (limit = 50) => request<Tip[]>(`/api/tips/all?limit=${limit}`),
  tipDetail: (id: number) => request<TipDetail>(`/api/tips/${id}`),
  weeklyAko: (days = 14, minLegs = 5, maxLegs = 8) =>
    request<Coupon>(
      `/api/tips/weekly-ako?horizon_days=${days}&min_legs=${minLegs}&max_legs=${maxLegs}`,
    ),
  weeklyTop: (params: {
    days?: number;
    minProbability?: number;
    minExpectedValue?: number;
    minBookmakers?: number;
    limit?: number;
  } = {}) => {
    const qs = new URLSearchParams({
      horizon_days: String(params.days ?? 7),
      min_probability: String(params.minProbability ?? 0.55),
      min_expected_value: String(params.minExpectedValue ?? 0.03),
      min_bookmakers: String(params.minBookmakers ?? 1),
      limit: String(params.limit ?? 20),
    });
    return request<WeeklyTip[]>(`/api/tips/weekly-top?${qs.toString()}`);
  },
  backtest: (days = 30) => request<Backtest>(`/api/backtest?days=${days}`),
  refresh: () =>
    request<{ status: string; inserted: number }>("/api/refresh", {
      method: "POST",
    }),
};

/** Mapowanie kodów selection na czytelne etykiety. */
export const SELECTION_LABELS: Record<string, string> = {
  HOME: "Wygrana gospodarza (1)",
  DRAW: "Remis (X)",
  AWAY: "Wygrana gości (2)",
  OVER_2_5: "Powyżej 2.5 gola",
  UNDER_2_5: "Poniżej 2.5 gola",
  BTTS_YES: "Obie drużyny strzelą - TAK",
  BTTS_NO: "Obie drużyny strzelą - NIE",
};
