import { Badge } from "@/components/ui/badge";

export const QUALITY_META: Record<string, { label: string; tone: "verified" | "partial" | "unavailable"; explain: string }> = {
  good: { label: "Coherent", tone: "verified", explain: "Reviewed as a coherent, specific topic (status: keep)." },
  mixed: { label: "Mixed", tone: "partial", explain: "Members span more than one idea; kept but flagged (status: mixed_unresolved)." },
  vague: { label: "Low specificity", tone: "unavailable", explain: "Generic statements with little distinguishing content (status: low_specificity)." },
};

export function QualityBadge({ quality }: { quality: string | null }) {
  const m = quality ? QUALITY_META[quality] : undefined;
  if (!m) return <Badge tone="outline">unrated</Badge>;
  return (
    <Badge tone={m.tone} title={m.explain}>
      {m.label}
    </Badge>
  );
}
