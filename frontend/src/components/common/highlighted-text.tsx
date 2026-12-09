"use client";
import { memo, useMemo } from "react";
import { segment, type Annotation } from "@/lib/highlight";

export interface Layer {
  kind: string;
  color: string;
  label: string;
}

/**
 * Renders posting text with evidence spans. Text is rendered as React text nodes (never HTML), so posting content
 * cannot inject markup. Overlapping spans are preserved; the segment takes the colour of the highest-priority layer.
 */
export const HighlightedText = memo(function HighlightedText({
  text,
  annotations,
  layers,
  active,
  onSelect,
  find = [],
}: {
  text: string;
  annotations: Annotation[];
  layers: Layer[];
  active?: string | null;
  onSelect?: (id: string) => void;
  find?: [number, number][];
}) {
  const priority = useMemo(() => new Map(layers.map((l, i) => [l.kind, i])), [layers]);
  const color = useMemo(() => new Map(layers.map((l) => [l.kind, l.color])), [layers]);
  const findAnns: Annotation[] = useMemo(() => find.map(([s, e], i) => ({ id: `find:${i}`, start: s, end: e, kind: "find" })), [find]);
  const segs = useMemo(() => segment(text, [...annotations.filter((a) => priority.has(a.kind)), ...findAnns]), [text, annotations, findAnns, priority]);

  return (
    <div className="text-[14px] leading-[1.75] whitespace-pre-wrap text-fg-2">
      {segs.map((s) => {
        const found = s.annotations.some((a) => a.kind === "find");
        const anns = s.annotations.filter((a) => a.kind !== "find").sort((a, b) => (priority.get(a.kind) ?? 9) - (priority.get(b.kind) ?? 9) || b.start - a.start);
        const top = anns.find((a) => a.id === active) ?? anns[0];
        let node: React.ReactNode = s.text;
        if (found) node = <mark className="find">{node}</mark>;
        if (!top) return <span key={s.start}>{node}</span>;
        const isActive = anns.some((a) => a.id === active);
        return (
          <mark
            key={s.start}
            className="hl"
            data-active={isActive ? "true" : undefined}
            data-ann={top.id}
            data-multi={anns.length > 1 ? "true" : undefined}
            style={{ ["--hl" as string]: color.get(top.kind) }}
            onClick={onSelect ? () => onSelect(top.id) : undefined}
            title={anns.length > 1 ? `${anns.length} overlapping evidence spans` : undefined}
          >
            {node}
          </mark>
        );
      })}
    </div>
  );
});
