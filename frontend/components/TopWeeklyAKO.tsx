import { type Coupon, SELECTION_LABELS } from "@/lib/api";
import { formatKickoff, money, odds, pct } from "@/lib/format";

/**
 * "TOP TYDZIEŃ AKO" - kupon na 7-14 dni: 5-8 zdarzeń, łączny kurs,
 * P(AKO) % i sugerowany stake.
 */
export function TopWeeklyAKO({ coupon }: { coupon: Coupon | null }) {
  return (
    <section className="space-y-4 rounded-lg border border-surfaceLight bg-surface p-5">
      <header className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">🏆 TOP TYDZIEŃ AKO</h2>
        {coupon && (
          <span className="text-xs text-muted">
            horyzont: {coupon.horizon_days} dni
          </span>
        )}
      </header>

      {!coupon ? (
        <p className="text-sm text-muted">
          Brak kuponu spełniającego kryteria (min 5 nóg, P(AKO) ≥ 40%).
          Spróbuj uruchomić <code>POST /api/refresh</code> żeby zaciągnąć
          świeże mecze.
        </p>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 rounded-md bg-surfaceLight/40 p-4 sm:grid-cols-4">
            <Stat label="Łączny kurs" value={odds(coupon.combined_odds)} />
            <Stat
              label="P(AKO)"
              value={pct(coupon.combined_probability)}
              accent
            />
            <Stat
              label="EV"
              value={`${(coupon.expected_value * 100).toFixed(1)}%`}
            />
            <Stat
              label="Sugerowany stake"
              value={money(coupon.suggested_stake_amount)}
              hint={pct(coupon.suggested_stake_pct, 2)}
            />
          </div>

          <ol className="divide-y divide-surfaceLight rounded-md border border-surfaceLight">
            {coupon.legs.map((leg, idx) => (
              <li
                key={`${leg.match.id}-${leg.selection}`}
                className="flex flex-col gap-1 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex flex-col gap-0.5">
                  <span className="text-xs text-muted">
                    {idx + 1}. {leg.match.league} ·{" "}
                    {formatKickoff(leg.match.kickoff)}
                  </span>
                  <span className="font-medium">
                    {leg.match.home_team}{" "}
                    <span className="text-muted">vs</span>{" "}
                    {leg.match.away_team}
                  </span>
                  <span className="text-sm text-accent">
                    {SELECTION_LABELS[leg.selection] ?? leg.selection}
                  </span>
                </div>
                <div className="text-right text-sm">
                  <div className="text-muted">P {pct(leg.probability)}</div>
                  <div className="font-semibold">{odds(leg.best_odds)}</div>
                </div>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

function Stat({
  label,
  value,
  hint,
  accent,
}: {
  label: string;
  value: string;
  hint?: string;
  accent?: boolean;
}) {
  return (
    <div>
      <div className="text-xs uppercase tracking-wider text-muted">{label}</div>
      <div
        className={`text-xl font-bold ${accent ? "text-accent" : "text-slate-100"}`}
      >
        {value}
      </div>
      {hint && <div className="text-[11px] text-muted">{hint}</div>}
    </div>
  );
}
