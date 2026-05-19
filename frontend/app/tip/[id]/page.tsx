import Link from "next/link";
import { notFound } from "next/navigation";

import { AlertBanner } from "@/components/AlertBanner";
import { SELECTION_LABELS, api } from "@/lib/api";
import {
  confidenceColor,
  formatKickoff,
  money,
  odds,
  pct,
} from "@/lib/format";

// Strona detali typu - dynamiczna, brak ISR (typ może być świeżo settled).
export const dynamic = "force-dynamic";

const RATIONALE_LABELS: Record<string, string> = {
  diff_form_ppg: "Różnica formy (PPG)",
  h2h_home_winrate: "H2H - winrate gospodarza",
  h2h_away_winrate: "H2H - winrate gościa",
  diff_injuries: "Różnica kontuzji",
  diff_rest_days: "Różnica dni odpoczynku",
  importance: "Waga meczu",
};

export default async function TipDetailPage({
  params,
}: {
  params: { id: string };
}) {
  const tipId = Number(params.id);
  if (Number.isNaN(tipId)) {
    notFound();
  }

  let tip;
  try {
    tip = await api.tipDetail(tipId);
  } catch (e) {
    return (
      <AlertBanner
        variant="error"
        title="Nie udało się pobrać typu"
        message={e instanceof Error ? e.message : String(e)}
      />
    );
  }

  const settledLabel = !tip.settled
    ? "PENDING"
    : tip.won
      ? "WYGRANY"
      : "PRZEGRANY";
  const settledColor = !tip.settled
    ? "text-muted"
    : tip.won
      ? "text-accent"
      : "text-danger";

  return (
    <article className="space-y-6">
      <div className="text-sm">
        <Link href="/" className="text-muted hover:text-accent">
          ← Powrót do dashboardu
        </Link>
      </div>

      <header className="space-y-2">
        <div className="text-xs uppercase tracking-wider text-muted">
          {tip.match.league} · {formatKickoff(tip.match.kickoff)}
        </div>
        <h1 className="text-3xl font-semibold">
          {tip.match.home_team}{" "}
          <span className="text-muted">vs</span>{" "}
          {tip.match.away_team}
        </h1>
        <div className="text-base text-accent">
          Typ: {SELECTION_LABELS[tip.selection] ?? tip.selection}
        </div>
      </header>

      <section className="grid grid-cols-2 gap-4 rounded-lg border border-surfaceLight bg-surface p-5 sm:grid-cols-4">
        <Stat
          label="Prawdopodobieństwo"
          value={pct(tip.probability)}
          accent={tip.confidence.label === "HIGH"}
          hint={`${tip.confidence.label} confidence`}
        />
        <Stat label="Kurs średni" value={odds(tip.avg_odds)} />
        <Stat label="Kurs najlepszy" value={odds(tip.best_odds)} accent />
        <Stat
          label="EV"
          value={`${(tip.expected_value * 100).toFixed(2)}%`}
          hint={tip.expected_value > 0 ? "value bet ✅" : "brak edge"}
        />
        <Stat
          label="Sugerowany stake"
          value={pct(tip.suggested_stake_pct, 2)}
          hint="ćwierć-Kelly"
        />
        <Stat
          label="Status"
          value={settledLabel}
          className={settledColor}
        />
        {tip.created_at && (
          <Stat
            label="Wygenerowany"
            value={new Date(tip.created_at).toLocaleString("pl-PL")}
          />
        )}
      </section>

      <section className="space-y-3 rounded-lg border border-surfaceLight bg-surface p-5">
        <h2 className="text-lg font-semibold">Uzasadnienie</h2>
        {Object.keys(tip.rationale).length === 0 ? (
          <p className="text-sm text-muted">Brak metadanych dla tego typu.</p>
        ) : (
          <dl className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {Object.entries(tip.rationale)
              .filter(([key]) => key in RATIONALE_LABELS)
              .map(([key, value]) => (
                <div
                  key={key}
                  className="flex items-center justify-between rounded-md bg-surfaceLight/40 px-3 py-2"
                >
                  <dt className="text-sm text-muted">
                    {RATIONALE_LABELS[key]}
                  </dt>
                  <dd className="font-mono text-sm">
                    {typeof value === "number" ? value.toFixed(3) : String(value)}
                  </dd>
                </div>
              ))}
          </dl>
        )}
      </section>

      {tip.match.finished && tip.match.home_score !== null && (
        <section className="rounded-lg border border-surfaceLight bg-surface p-5">
          <h2 className="text-lg font-semibold">Wynik końcowy</h2>
          <div className="mt-2 text-2xl font-bold">
            {tip.match.home_score} : {tip.match.away_score}
          </div>
        </section>
      )}
    </article>
  );
}

function Stat({
  label,
  value,
  hint,
  accent,
  className,
}: {
  label: string;
  value: string;
  hint?: string;
  accent?: boolean;
  className?: string;
}) {
  return (
    <div>
      <div className="text-[11px] uppercase tracking-wider text-muted">
        {label}
      </div>
      <div
        className={`text-xl font-bold ${
          accent ? "text-accent" : ""
        } ${className ?? ""}`}
      >
        {value}
      </div>
      {hint && <div className="text-[11px] text-muted">{hint}</div>}
    </div>
  );
}
