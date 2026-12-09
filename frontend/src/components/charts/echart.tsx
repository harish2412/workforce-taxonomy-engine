"use client";
import { useTheme } from "next-themes";
import { useEffect, useMemo, useRef, useState } from "react";
import type { EChartsCoreOption, ECharts } from "echarts/core";
import { THEME_HEX, type ThemeHex } from "@/lib/colors";
import { Skeleton } from "@/components/ui/misc";
import { cn } from "@/lib/utils";

export type ChartTheme = { hex: ThemeHex; mode: "light" | "dark" };

export function useChartTheme(): ChartTheme {
  const { resolvedTheme } = useTheme();
  const mode = resolvedTheme === "light" ? "light" : "dark";
  return useMemo(() => ({ hex: THEME_HEX[mode], mode }), [mode]);
}

/** Shared styling: recessive axes and grid, text in text inks, tooltips styled like the app's popovers. */
export function base(t: ThemeHex) {
  return {
    backgroundColor: "transparent",
    textStyle: { fontFamily: "var(--font-geist-sans), ui-sans-serif, system-ui", color: t.text2, fontSize: 11 },
    animationDuration: 600,
    animationEasing: "cubicOut",
    tooltip: {
      backgroundColor: t.surface2 + "e6",
      borderColor: t.border,
      borderWidth: 1,
      padding: [10, 12],
      textStyle: { color: t.text, fontSize: 12 },
      extraCssText: "border-radius:14px;box-shadow:0 24px 48px -16px rgba(0,0,0,.45);backdrop-filter:blur(20px) saturate(160%);-webkit-backdrop-filter:blur(20px) saturate(160%);max-width:340px;white-space:normal;",
      confine: true,
    },
  };
}
export function axis(t: ThemeHex, extra: Record<string, unknown> = {}) {
  return {
    axisLine: { lineStyle: { color: t.border } },
    axisTick: { show: false },
    axisLabel: { color: t.muted, fontSize: 11 },
    splitLine: { lineStyle: { color: t.grid } },
    nameTextStyle: { color: t.muted, fontSize: 11 },
    ...extra,
  };
}

type Handlers = Record<string, (p: unknown) => void>;

export function EChart({
  option,
  height = 320,
  className,
  ariaLabel,
  onEvents,
  gl = false,
  notMerge = true,
}: {
  /** Options are built per theme; typed loosely because ECharts' option union is not inferable from literals. */
  option: (t: ChartTheme) => Record<string, unknown>;
  height?: number | string;
  className?: string;
  ariaLabel: string;
  onEvents?: Handlers;
  gl?: boolean;
  notMerge?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<ECharts | null>(null);
  const theme = useChartTheme();
  const [ready, setReady] = useState(false);
  const handlers = useRef(onEvents);
  useEffect(() => {
    handlers.current = onEvents;
  });
  const opt = useMemo(() => option(theme) as EChartsCoreOption, [option, theme]);

  useEffect(() => {
    let disposed = false;
    let ro: ResizeObserver | null = null;
    (async () => {
      const ec = (await import("./echarts-core")).default;
      if (gl) await import("echarts-gl");
      if (disposed || !ref.current) return;
      const c = ec.init(ref.current, undefined, { renderer: "canvas" });
      chart.current = c;
      for (const ev of Object.keys(handlers.current ?? {})) c.on(ev, (p: unknown) => handlers.current?.[ev]?.(p));
      ro = new ResizeObserver(() => c.resize());
      ro.observe(ref.current);
      setReady(true);
    })();
    return () => {
      disposed = true;
      ro?.disconnect();
      chart.current?.dispose();
      chart.current = null;
    };
  }, [gl]);

  useEffect(() => {
    if (ready && chart.current) chart.current.setOption({ aria: { enabled: true, label: { description: ariaLabel } }, ...opt }, { notMerge });
  }, [ready, opt, ariaLabel, notMerge]);

  return (
    <div className={cn("relative w-full", className)} style={{ height }}>
      <div ref={ref} role="img" aria-label={ariaLabel} className="absolute inset-0" />
      {!ready && <Skeleton className="absolute inset-0" />}
    </div>
  );
}
