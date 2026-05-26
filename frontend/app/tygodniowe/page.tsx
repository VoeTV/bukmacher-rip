import { AlertBanner } from "@/components/AlertBanner";
import { MethodologyCard } from "@/components/MethodologyCard";
import { WeeklyTopPicks } from "@/components/WeeklyTopPicks";
import { api, type WeeklyTip } from "@/lib/api";

// ISR co 5 min - kursy zmieniają się dynamicznie, ale nie aż tak szybko.
export const revalidate = 300;

type SearchParams = {
  days?: string;
  min_p?: string;
  min_ev?: string;
  min_books?: string;
  limit?: string;
};

/** Bezpieczny parser - clamp do dopuszczalnego zakresu z fallbackiem. */
function parseNumber(
  raw: string | undefined,
  fallback: number,
  min: number,
  max: number,
): number {
  if (!raw) return fallback;
  const n = Number(raw);
  if (Number.isNaN(n)) return fallback;
  return Math.max(min, Math.min(max, n));
}

export default async function WeeklyTopPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const days = parseNumber(searchParams.days, 7, 1, 21);
  const minProbability = parseNumber(searchParams.min_p, 0.55, 0, 1);
  const minExpectedValue = parseNumber(searchParams.min_ev, 0.03, 0, 1);
  const minBookmakers = parseNumber(searchParams.min_books, 1, 1, 20);
  const limit = parseNumber(searchParams.limit, 20, 1, 100);

  let picks: WeeklyTip[] = [];
  let error: string | null = null;
  try {
    picks = await api.weeklyTop({
      days,
      minProbability,
      minExpectedValue,
      minBookmakers,
      limit,
    });
  } catch (err) {
    error = err instanceof Error ? err.message : String(err);
  }

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold tracking-tight">
          🏅 TOP {limit} typów na tydzień
        </h1>
        <p className="text-sm text-muted">
          Ranking picków na najbliższe {days} dni. Składowe scoringu: model
          ML, Expected Value, zgoda bukmacherów, Kelly stake.
        </p>
      </header>

      {error && (
        <AlertBanner
          variant="error"
          title="Backend niedostępny"
          message={`Nie udało się pobrać picków: ${error}. Sprawdź czy uvicorn jest uruchomiony i czy model jest wytrenowany.`}
        />
      )}

      <FilterBar
        days={days}
        minProbability={minProbability}
        minExpectedValue={minExpectedValue}
        minBookmakers={minBookmakers}
        limit={limit}
      />

      <MethodologyCard />

      <WeeklyTopPicks picks={picks} />

      <p className="text-xs text-muted">
        Pamiętaj: Top #1 nie znaczy &quot;wygra&quot;. To pick z najlepszą równowagą
        sygnałów. Nawet pick z composite score 0.85 ma normalną
        dystrybucję outcome&apos;ów - długie serie strat są nieuniknione.
        Trzymaj się stake&apos;u Kelly i nigdy nie chase&apos;uj strat.
      </p>
    </div>
  );
}

/**
 * Pasek filtrów - czysty HTML form z method=GET. Nie wymagamy
 * "use client" bo wszystko leci przez query string i SSR.
 */
function FilterBar({
  days,
  minProbability,
  minExpectedValue,
  minBookmakers,
  limit,
}: {
  days: number;
  minProbability: number;
  minExpectedValue: number;
  minBookmakers: number;
  limit: number;
}) {
  return (
    <form
      method="get"
      className="grid grid-cols-2 gap-3 rounded-lg border border-surfaceLight bg-surface p-4 sm:grid-cols-5"
    >
      <Field
        name="days"
        label="Horyzont (dni)"
        type="number"
        min={1}
        max={21}
        defaultValue={days}
      />
      <Field
        name="min_p"
        label="Min. P(model)"
        type="number"
        min={0}
        max={1}
        step={0.05}
        defaultValue={minProbability}
      />
      <Field
        name="min_ev"
        label="Min. EV"
        type="number"
        min={0}
        max={1}
        step={0.01}
        defaultValue={minExpectedValue}
      />
      <Field
        name="min_books"
        label="Min. bukmacherów"
        type="number"
        min={1}
        max={20}
        defaultValue={minBookmakers}
      />
      <Field
        name="limit"
        label="Liczba picków"
        type="number"
        min={1}
        max={100}
        defaultValue={limit}
      />
      <button
        type="submit"
        className="col-span-2 mt-1 rounded-md bg-accent px-3 py-2 text-sm font-semibold text-background hover:opacity-90 sm:col-span-5"
      >
        Zastosuj filtry
      </button>
    </form>
  );
}

function Field({
  name,
  label,
  ...inputProps
}: {
  name: string;
  label: string;
} & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted">
      {label}
      <input
        {...inputProps}
        name={name}
        className="rounded-md border border-surfaceLight bg-surfaceLight/40 px-2 py-1.5 text-sm text-slate-100 focus:border-accent focus:outline-none"
      />
    </label>
  );
}
