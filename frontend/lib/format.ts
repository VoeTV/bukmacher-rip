/**
 * Pomocnicze funkcje formatujące - centralizacja, by frontend był spójny.
 */

export function pct(value: number, digits = 1): string {
  return `${(value * 100).toFixed(digits)}%`;
}

export function odds(value: number): string {
  return value.toFixed(2);
}

export function money(value: number, currency = "PLN"): string {
  return `${value.toFixed(2)} ${currency}`;
}

export function formatKickoff(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString("pl-PL", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function confidenceColor(label: "HIGH" | "MEDIUM" | "LOW"): string {
  switch (label) {
    case "HIGH":
      return "text-accent";
    case "MEDIUM":
      return "text-warn";
    default:
      return "text-muted";
  }
}
