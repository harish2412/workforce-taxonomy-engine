"use client";
import { useCallback, useMemo } from "react";
import { EChart, axis, base, type ChartTheme } from "@/components/charts/echart";
import type { ScopeRow } from "@/schemas/snapshot";

/** Strip plot: top-task score per test initiative, coloured by the expected status, with the threshold marked. */
export function ScopeStrip({ rows, threshold }: { rows: ScopeRow[]; threshold: number }) {
  const option = useCallback(
    ({ hex }: ChartTheme) => {
      const cats = ["supported", "partial", "out_of_scope"] as const;
      const col = { supported: hex.verified, partial: hex.partial, out_of_scope: hex.out };
      const label = { supported: "Supported", partial: "Partial", out_of_scope: "Out of scope" };
      return {
        ...base(hex),
        grid: { left: 110, right: 24, top: 30, bottom: 36 },
        legend: { top: 0, right: 0, textStyle: { color: hex.text2, fontSize: 11 }, itemWidth: 10, itemHeight: 10, data: ["Correct", "Wrong"] },
        tooltip: { ...base(hex).tooltip, formatter: (p: { data: { r: ScopeRow } }) => { const r = p.data.r; return `<div style="font-weight:600;max-width:300px;white-space:normal">${r.initiative}</div><div style="margin-top:4px">score <b>${r.top_task_score.toFixed(3)}</b> · ${r.tasks_above_threshold} tasks ≥ t</div><div>expected ${r.expected_status.replace("_", " ")} · predicted ${r.predicted_status.replace("_", " ")}</div><div style="opacity:.7">${r.top_task}</div>`; } },
        xAxis: { type: "value", min: 0.2, max: 0.85, name: "top task score", nameLocation: "middle", nameGap: 24, ...axis(hex) },
        yAxis: { type: "category", data: cats.map((c) => label[c]), inverse: true, name: "expected", ...axis(hex, { splitLine: { show: false } }) },
        series: [
          {
            name: "Correct",
            type: "scatter",
            symbolSize: 11,
            data: rows.filter((r) => r.correct).map((r, i) => ({ value: [r.top_task_score, label[r.expected_status]], r, itemStyle: { color: col[r.expected_status], borderColor: hex.surface, borderWidth: 2 }, symbolOffset: [0, ((i % 5) - 2) * 3] })),
            itemStyle: { color: hex.verified },
            markLine: { symbol: "none", silent: true, label: { formatter: `threshold ${threshold}`, color: hex.text2, fontSize: 10 }, lineStyle: { color: hex.text2, type: "dashed" }, data: [{ xAxis: threshold }] },
          },
          {
            name: "Wrong",
            type: "scatter",
            symbol: "diamond",
            symbolSize: 13,
            data: rows.filter((r) => !r.correct).map((r) => ({ value: [r.top_task_score, label[r.expected_status]], r, itemStyle: { color: "transparent", borderColor: col[r.expected_status], borderWidth: 2 } })),
            itemStyle: { color: "transparent", borderColor: hex.muted, borderWidth: 2 },
          },
        ],
      };
    },
    [rows, threshold],
  );
  return <EChart option={option} height={260} ariaLabel="Strip plot of top task score per test initiative by expected scope status, with the weak-match threshold" />;
}

/** Leiden resolution sweep: two measures with different scales get two small charts sharing an x axis. */
type SweepRow = { topics: number; stability_ari: number; silhouette: number; coverage: number };
function sweepOption(rows: SweepRow[], chosen: number, key: "stability_ari" | "silhouette", title: string) {
  return ({ hex }: ChartTheme) => ({
      ...base(hex),
      grid: { left: 44, right: 12, top: 24, bottom: 30 },
      tooltip: { ...base(hex).tooltip, trigger: "axis", formatter: (ps: { data: [number, number] }[]) => `${ps[0]!.data[0]} topics<br/>${title}: <b>${ps[0]!.data[1].toFixed(3)}</b>` },
      xAxis: { type: "value", name: "topics", nameLocation: "middle", nameGap: 20, min: "dataMin", max: "dataMax", ...axis(hex) },
      yAxis: { type: "value", name: title, scale: true, ...axis(hex, { nameTextStyle: { color: hex.muted, fontSize: 11, align: "left" } }) },
      series: [
        {
          type: "line",
          data: [...rows].sort((a, b) => a.topics - b.topics).map((r) => [r.topics, r[key]]),
          symbol: "circle",
          symbolSize: 6,
          lineStyle: { width: 2, color: hex.accent },
          itemStyle: { color: hex.accent },
          markLine: { symbol: "none", silent: true, label: { formatter: `chosen ${chosen}`, color: hex.text2, fontSize: 10 }, lineStyle: { color: hex.partial, type: "dashed" }, data: [{ xAxis: chosen }] },
        },
      ],
    });
}

export function SweepCharts({ rows, chosen }: { rows: SweepRow[]; chosen: number }) {
  const a = useMemo(() => sweepOption(rows, chosen, "stability_ari", "stability ARI"), [rows, chosen]);
  const b = useMemo(() => sweepOption(rows, chosen, "silhouette", "silhouette"), [rows, chosen]);
  return (
    <div className="grid gap-2 md:grid-cols-2">
      <EChart option={a} height={200} ariaLabel="Stability ARI across the Leiden resolution sweep" />
      <EChart option={b} height={200} ariaLabel="Silhouette across the Leiden resolution sweep" />
    </div>
  );
}
