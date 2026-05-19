"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { Backtest } from "@/lib/api";
import { money, pct } from "@/lib/format";

/**
 * Wykres ROI - kumulacyjny zysk z hipotetycznego stake'owania według
 * strategii ćwierć-Kelly. Dane z `/api/backtest`.
 */
export function ROIChart({
  backtest,
  windowDays,
}: {
  backtest: Backtest;
  windowDays: number;
}) {
  const data = backtest.history.map((p) => ({
    date: new Date(p.date).toLocaleDateString("pl-PL", {
      day: "2-digit",
      month: "short",
    }),
    bankroll: Number(p.bankroll.toFixed(2)),
    profit: Number(p.cumulative_profit.toFixed(2)),
  }));

  return (
    <section className="space-y-4 rounded-lg border border-surfaceLight bg-surface p-5">
      <header className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">
          📈 Historyczny ROI ({windowDays} dni)
        </h2>
        <div className="flex gap-4 text-sm">
          <Stat label="Hit rate" value={pct(backtest.hit_rate)} />
          <Stat label="ROI" value={`${backtest.roi_percent.toFixed(2)}%`} />
          <Stat label="Profit" value={money(backtest.profit)} />
          <Stat
            label="Max DD"
            value={`${backtest.max_drawdown_percent.toFixed(2)}%`}
          />
        </div>
      </header>

      {data.length === 0 ? (
        <p className="text-sm text-muted">
          Brak settled tipów w wybranym oknie. Backtest wymaga zakończonych
          meczów z oznaczonym wynikiem.
        </p>
      ) : (
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid stroke="#1f2a44" strokeDasharray="3 3" />
              <XAxis dataKey="date" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip
                contentStyle={{
                  background: "#0b1220",
                  border: "1px solid #1f2a44",
                  borderRadius: 6,
                }}
                labelStyle={{ color: "#cbd5e1" }}
              />
              <Line
                type="monotone"
                dataKey="bankroll"
                stroke="#10b981"
                strokeWidth={2}
                dot={false}
                name="Bankroll"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="text-right">
      <div className="text-[11px] uppercase tracking-wider text-muted">
        {label}
      </div>
      <div className="font-semibold">{value}</div>
    </div>
  );
}
