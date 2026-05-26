import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "bukmacher-rip - Profesjonalna analiza bukmacherska",
  description:
    "Model ML, value bets, optymalizator AKO i Kelly Criterion. Narzędzie edukacyjne.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="pl">
      <body className="font-sans">
        <header className="border-b border-surfaceLight bg-surface">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
            <div>
              <h1 className="text-xl font-semibold tracking-tight">
                <span className="text-accent">●</span> bukmacher-rip
              </h1>
              <p className="text-xs text-muted">
                Analiza bukmacherska z modelem ML i Kelly Criterion
              </p>
            </div>
            <nav className="flex gap-4 text-sm">
              <a href="/">Dashboard</a>
              <a href="/tygodniowe">TOP tygodnia</a>
              <a href="/api/docs" target="_blank" rel="noreferrer">
                API
              </a>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>
        <footer className="border-t border-surfaceLight px-6 py-4 text-xs text-muted">
          ⚠️ Aplikacja edukacyjna. Hazard wiąże się z ryzykiem utraty środków.
          Korzystając akceptujesz, że odpowiedzialność za decyzje finansowe
          spoczywa wyłącznie na Tobie.
        </footer>
      </body>
    </html>
  );
}
