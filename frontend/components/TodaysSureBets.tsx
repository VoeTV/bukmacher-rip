import Link from "next/link";

import { SELECTION_LABELS, type Tip } from "@/lib/api";
import {
  confidenceColor,
  formatKickoff,
  odds,
  pct,
} from "@/lib/format";

/**
 * Sekcja "DZISIEJSZE PEWNIAKI" - 3-5 najpewniejszych typów na najbliższe 36h.
 */
export function TodaysSureBets({ tips }: { tips: Tip[] }) {
  return (
    <section className="space-y-4">
      <h2 className="text-lg font-semibold">🎯 Dzisiejsze pewniaki</h2>
      {tips.length === 0 ? (
        <p className="text-sm text-muted">
          Brak typów spełniających próg confidence ≥ 75% w najbliższych 36h.
          Załaduj dane: <code>POST /api/refresh</code> lub{" "}
          <code>python -m app.db.seed</code>.
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {tips.map((tip, idx) => (
            <article
              key={`${tip.match.id}-${tip.selection}-${idx}`}
              className="rounded-lg border border-surfaceLight bg-surface p-4"
            >
              <div className="flex items-center justify-between text-xs text-muted">
                <span>{tip.match.league}</span>
                <span>{formatKickoff(tip.match.kickoff)}</span>
              </div>
              <h3 className="mt-2 font-medium">
                {tip.match.home_team}{" "}
                <span className="text-muted">vs</span>{" "}
                {tip.match.away_team}
              </h3>
              <div className="mt-2 text-sm">
                Typ:{" "}
                <span className="font-semibold">
                  {SELECTION_LABELS[tip.selection] ?? tip.selection}
                </span>
              </div>
              <div className="mt-3 flex items-end justify-between">
                <div>
                  <div className="text-xs text-muted">Prawdopodobieństwo</div>
                  <div
                    className={`text-2xl font-bold ${confidenceColor(
                      tip.confidence.label,
                    )}`}
                  >
                    {pct(tip.probability)}
                  </div>
                  <div className="text-[11px] uppercase tracking-wider text-muted">
                    {tip.confidence.label} confidence
                  </div>
                </div>
                <div className="text-right text-sm">
                  <div className="text-muted">Kurs</div>
                  <div className="font-semibold">{odds(tip.best_odds)}</div>
                  <div className="mt-1 text-xs text-muted">
                    EV: {(tip.expected_value * 100).toFixed(1)}%
                  </div>
                  <div className="text-xs text-muted">
                    Stake: {pct(tip.suggested_stake_pct, 2)}
                  </div>
                </div>
              </div>
              {tip.id !== null && (
                <Link
                  href={`/tip/${tip.id}`}
                  className="mt-3 inline-block text-xs"
                >
                  Szczegóły →
                </Link>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
