/**
 * Banner informacyjny u góry dashboardu - alerty (problemy z API,
 * brak modelu, ważne komunikaty).
 */
type Variant = "info" | "warn" | "error";

const VARIANT_STYLES: Record<Variant, string> = {
  info: "border-accent/40 bg-accent/10 text-accent",
  warn: "border-warn/40 bg-warn/10 text-warn",
  error: "border-danger/40 bg-danger/10 text-danger",
};

export function AlertBanner({
  variant = "info",
  title,
  message,
}: {
  variant?: Variant;
  title: string;
  message: string;
}) {
  return (
    <div
      className={`mb-6 rounded-md border px-4 py-3 text-sm ${VARIANT_STYLES[variant]}`}
      role="alert"
    >
      <div className="font-semibold">{title}</div>
      <div className="opacity-90">{message}</div>
    </div>
  );
}
