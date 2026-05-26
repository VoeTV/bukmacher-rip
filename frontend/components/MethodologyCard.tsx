/**
 * Karta wyjaśniająca uczciwie SKĄD biorą się "najlepsze typy".
 *
 * Świadomie unikamy języka typu "niezawodne", "pewniaki 100%" itd. To
 * narzędzie analityczne, nie maszyna do wygrywania. Hazard ma ujemną EV
 * dla większości graczy - nawet z modelem.
 */
export function MethodologyCard() {
  return (
    <section className="space-y-3 rounded-lg border border-surfaceLight bg-surface p-5">
      <h2 className="text-lg font-semibold">Jak liczymy ranking?</h2>
      <p className="text-sm text-muted">
        Każdy typ dostaje <em>composite score</em> (0–1) złożony z czterech
        niezależnych sygnałów. Im wyższy, tym bardziej spójna sytuacja
        analityczna - ale to nadal{" "}
        <strong className="text-warn">prawdopodobieństwo, nie pewność.</strong>
      </p>
      <ul className="grid gap-3 text-sm sm:grid-cols-2">
        <Component
          weight="45%"
          name="Probability (model ML)"
          description="P(zdarzenie) z naszego modelu po kalibracji Platta. Fundament - bez wystarczającego P nie ma sensu rozważać reszty."
        />
        <Component
          weight="30%"
          name="Expected Value"
          description="Przewaga matematyczna: P(model) × kurs średni − 1. Mierzy ile potencjalnie 'odbiera się' bukmacherowi z marży."
        />
        <Component
          weight="15%"
          name="Market consensus"
          description="Zgoda między bukmacherami. Niska wariancja kursów = dojrzała linia rynkowa. Lepszy substytut 'konsensusu typerów' bo bukmacherzy mają realny pieniądz na linii."
        />
        <Component
          weight="10%"
          name="Kelly stake"
          description="Sugerowany udział bankrolla z fractional Kelly (cap 10%). Wyższy = wyższy edge × pewność."
        />
      </ul>
      <div className="rounded-md border border-warn/40 bg-warn/10 px-3 py-2 text-xs text-warn">
        <strong>Czego tu NIE ma:</strong> tipsterów z Telegramu, &quot;darmowych
        VIP-ów&quot;, &quot;guru&quot;. Ich track record jest zwykle nieaudytowalny (cherry
        picking), a badania (Forrest &amp; Simmons) pokazują że jako grupa
        nie biją rynku po marży. Jedyna wiarygodna walidacja to{" "}
        <em>closing line value</em> - patrz <code>/api/backtest</code>.
      </div>
    </section>
  );
}

function Component({
  weight,
  name,
  description,
}: {
  weight: string;
  name: string;
  description: string;
}) {
  return (
    <li className="rounded-md border border-surfaceLight bg-surfaceLight/40 p-3">
      <div className="flex items-baseline justify-between">
        <span className="font-semibold">{name}</span>
        <span className="text-xs text-accent">waga {weight}</span>
      </div>
      <p className="mt-1 text-xs text-muted">{description}</p>
    </li>
  );
}
