import Link from "next/link";

import { SELECTION_LABELS, type Tip } from "@/lib/api";
import { confidenceColor, formatKickoff, odds, pct } from "@/lib/format";

/**
 * Tabela ostatnich typów - widok historii zapisanych w DB.
 */
export function TipsHistoryTable({ tips }: { tips: Tip[] }) {
  return (
    <section className="rounded-lg border border-surfaceLight bg-surface">
      <header className="flex items-center justify-between border-b border-surfaceLight p-5">
        <h2 className="text-lg font-semibold">📋 Historia typów</h2>
        <span className="text-xs text-muted">{tips.length} pozycji</span>
      </header>

      {tips.length === 0 ? (
        <p className="p-5 text-sm text-muted">
          Brak zapisanych typów. Typy są persystowane gdy backend wygeneruje je
          dla nadchodzących meczów.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-surfaceLight/50 text-left text-xs uppercase tracking-wider text-muted">
              <tr>
                <th className="px-4 py-2">Mecz</th>
                <th className="px-4 py-2">Liga</th>
                <th className="px-4 py-2">Termin</th>
                <th className="px-4 py-2">Typ</th>
                <th className="px-4 py-2">Kurs</th>
                <th className="px-4 py-2">P(wygrana)</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {tips.map((tip) => (
                <tr
                  key={`${tip.id}-${tip.selection}`}
                  className="border-t border-surfaceLight"
                >
                  <td className="px-4 py-2">
                    {tip.match.home_team}{" "}
                    <span className="text-muted">vs</span>{" "}
                    {tip.match.away_team}
                  </td>
                  <td className="px-4 py-2 text-muted">{tip.match.league}</td>
                  <td className="px-4 py-2 text-muted">
                    {formatKickoff(tip.match.kickoff)}
                  </td>
                  <td className="px-4 py-2">
                    {SELECTION_LABELS[tip.selection] ?? tip.selection}
                  </td>
                  <td className="px-4 py-2">{odds(tip.best_odds)}</td>
                  <td
                    className={`px-4 py-2 font-medium ${confidenceColor(
                      tip.confidence.label,
                    )}`}
                  >
                    {pct(tip.probability)}
                  </td>
                  <td className="px-4 py-2">
                    <StatusPill tip={tip} />
                  </td>
                  <td className="px-4 py-2">
                    {tip.id !== null && (
                      <Link
                        href={`/tip/${tip.id}`}
                        className="text-xs text-accent"
                      >
                        Detale
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function StatusPill({ tip }: { tip: Tip }) {
  // dla TipOut bez settled flag - traktujemy jako "PENDING"
  return <span className="text-xs text-muted">PENDING</span>;
}
