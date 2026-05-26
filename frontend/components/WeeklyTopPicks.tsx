import Link from "next/link";

import { SELECTION_LABELS, type WeeklyTip } from "@/lib/api";
import { confidenceColor, formatKickoff, odds, pct } from "@/lib/format";

/**
 * Ranking N najlepszych picków na nadchodzący tydzień.
 *
 * Każdy pick ma:
 * - rank (kolejność 1..N po composite score)
 * - score breakdown w formie 4 mini-słupków (probability / EV / consensus / Kelly)
 * - szczegóły meczu, kursy, EV
 */
export function WeeklyTopPicks({ picks }: { picks: WeeklyTip[] }) {
  if (picks.length === 0) {
    return (
      <section className="rounded-lg border border-surfaceLight bg-surface p-5 text-sm text-muted">
        <h2 className="mb-2 text-lg font-semibold text-slate-100">
          Brak picków pasujących do filtrów
        </h2>
        <p>
          Brak meczów spełniających kryteria w wybranym horyzoncie. Spróbuj:
        </p>
        <ul className="ml-5 mt-2 list-disc space-y-1">
          <li>obniżyć min. probability lub min. EV</li>
          <li>
            wgrać świeże dane: <code>POST /api/refresh</code> lub{" "}
            <code>python -m app.db.seed</code>
          </li>
          <li>zwiększyć horyzont (max 21 dni)</li>
        </ul>
      </section>
    );
  }

  return (
    <ol className="space-y-3">
      {picks.map((pick) => (
        <PickRow key={`${pick.match.id}-${pick.selection}-${pick.rank}`} pick={pick} />
      ))}
    </ol>
  );
}

function PickRow({ pick }: { pick: WeeklyTip }) {
  return (
    <li className="rounded-lg border border-surfaceLight bg-surface p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-stretch sm:justify-between">
        {/* Rank + meta */}
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-accent/15 text-lg font-bold text-accent">
            #{pick.rank}
          </div>
          <div className="flex flex-col">
            <span className="text-xs text-muted">
              {pick.match.league} · {formatKickoff(pick.match.kickoff)}
            </span>
            <span className="font-medium">
              {pick.match.home_team}{" "}
              <span className="text-muted">vs</span> {pick.match.away_team}
            </span>
            <span className="mt-1 text-sm text-accent">
              Typ: {SELECTION_LABELS[pick.selection] ?? pick.selection}
            </span>
            {pick.id !== null && (
              <Link href={`/tip/${pick.id}`} className="mt-1 text-xs">
                Szczegóły →
              </Link>
            )}
          </div>
        </div>

        {/* Stats column */}
        <div className="grid grid-cols-3 gap-3 text-sm sm:w-[280px]">
          <Stat
            label="P(model)"
            value={pct(pick.probability)}
            highlight={confidenceColor(pick.confidence.label)}
          />
          <Stat label="Kurs" value={odds(pick.best_odds)} />
          <Stat
            label="EV"
            value={`${(pick.expected_value * 100).toFixed(1)}%`}
            highlight={pick.expected_value >= 0.05 ? "text-accent" : undefined}
          />
        </div>
      </div>

      {/* Score breakdown */}
      <ScoreBars pick={pick} />
    </li>
  );
}

function Stat({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string;
  highlight?: string;
}) {
  return (
    <div className="rounded-md bg-surfaceLight/40 p-2 text-center">
      <div className="text-[10px] uppercase tracking-wider text-muted">
        {label}
      </div>
      <div className={`text-base font-semibold ${highlight ?? "text-slate-100"}`}>
        {value}
      </div>
    </div>
  );
}

function ScoreBars({ pick }: { pick: WeeklyTip }) {
  const rawEv = pick.score.expected_value;
  // EV znormalizowany na display: tanh(EV * 5) - taka sama skala jak w backendzie.
  const evNormalized = Math.tanh(rawEv * 5);
  // Kelly cap = 0.10, więc dzielimy przez 0.10 dla wizualizacji 0..1.
  const kellyNormalized = Math.min(1, pick.score.kelly_stake / 0.1);

  return (
    <div className="mt-3 space-y-1.5 border-t border-surfaceLight pt-3">
      <div className="flex items-center justify-between text-xs">
        <span className="text-muted">
          Composite score · bukmacherów: {pick.score.n_bookmakers}
        </span>
        <span className="font-mono text-base font-bold text-accent">
          {pick.score.composite.toFixed(3)}
        </span>
      </div>
      <Bar label="Probability" value={pick.score.probability} display={pct(pick.score.probability)} />
      <Bar
        label="EV"
        value={evNormalized}
        display={`${(rawEv * 100).toFixed(1)}%`}
      />
      <Bar
        label="Market consensus"
        value={pick.score.market_consensus}
        display={pct(pick.score.market_consensus)}
      />
      <Bar
        label="Kelly stake"
        value={kellyNormalized}
        display={pct(pick.score.kelly_stake, 2)}
      />
    </div>
  );
}

function Bar({
  label,
  value,
  display,
}: {
  label: string;
  value: number; // 0..1 do szerokości słupka
  display: string;
}) {
  const width = `${Math.max(0, Math.min(1, value)) * 100}%`;
  return (
    <div className="grid grid-cols-[120px_1fr_60px] items-center gap-2 text-xs">
      <span className="text-muted">{label}</span>
      <div className="h-1.5 overflow-hidden rounded-full bg-surfaceLight">
        <div className="h-full rounded-full bg-accent" style={{ width }} />
      </div>
      <span className="text-right font-mono text-muted">{display}</span>
    </div>
  );
}
