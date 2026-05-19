import { AlertBanner } from "@/components/AlertBanner";
import { ROIChart } from "@/components/ROIChart";
import { TipsHistoryTable } from "@/components/TipsHistoryTable";
import { TodaysSureBets } from "@/components/TodaysSureBets";
import { TopWeeklyAKO } from "@/components/TopWeeklyAKO";
import { api, type Backtest, type Coupon, type Tip } from "@/lib/api";

// Server component (Next 14 App Router) - fetchuje dane po stronie serwera
// równolegle. ISR co 5 min - kompromis między świeżością a obciążeniem API.
export const revalidate = 300;

const BACKTEST_DAYS = 30;

export default async function DashboardPage() {
  const result = await Promise.allSettled([
    api.tipsToday(5),
    api.weeklyAko(14, 5, 8),
    api.backtest(BACKTEST_DAYS),
    api.tipsAll(20),
  ]);

  const [todayRes, akoRes, backtestRes, historyRes] = result;
  const tipsToday: Tip[] =
    todayRes.status === "fulfilled" ? todayRes.value : [];
  const coupon: Coupon | null =
    akoRes.status === "fulfilled" ? akoRes.value : null;
  const backtest: Backtest | null =
    backtestRes.status === "fulfilled" ? backtestRes.value : null;
  const history: Tip[] =
    historyRes.status === "fulfilled" ? historyRes.value : [];

  const errors = result
    .map((r, idx) =>
      r.status === "rejected"
        ? `${["tipsToday", "weeklyAko", "backtest", "tipsAll"][idx]}: ${r.reason instanceof Error ? r.reason.message : String(r.reason)}`
        : null,
    )
    .filter((x): x is string => x !== null);

  return (
    <div className="space-y-8">
      {errors.length > 0 && (
        <AlertBanner
          variant="warn"
          title="Częściowy problem z backendem"
          message={`Niektóre endpointy zwróciły błąd: ${errors.join(" | ")}. Upewnij się, że backend działa (uvicorn app.main:app) i model jest wytrenowany.`}
        />
      )}

      <TopWeeklyAKO coupon={coupon} />
      <TodaysSureBets tips={tipsToday} />
      {backtest && <ROIChart backtest={backtest} windowDays={BACKTEST_DAYS} />}
      <TipsHistoryTable tips={history} />
    </div>
  );
}
