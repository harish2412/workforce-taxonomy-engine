import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...v: ClassValue[]) => twMerge(clsx(v));

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

/** All formatters return "—" for missing values: an unavailable metric is never shown as zero. */
export const fmt = {
  int: (v: unknown) => (isNum(v) ? Math.round(v).toLocaleString("en-US") : "—"),
  pct: (v: unknown, d = 1) => (isNum(v) ? `${(v * 100).toFixed(d)}%` : "—"),
  pct0: (v: unknown) => (isNum(v) ? `${Math.round(v * 100)}%` : "—"),
  score: (v: unknown, d = 3) => (isNum(v) ? v.toFixed(d) : "—"),
  num: (v: unknown, d = 2) => (isNum(v) ? v.toFixed(d) : "—"),
  lift: (v: unknown) => (isNum(v) ? `${v.toFixed(2)}×` : "—"),
};

export function pluralize(n: number, one: string, many = `${one}s`) {
  return `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
}

export function titleCase(s: string) {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}
