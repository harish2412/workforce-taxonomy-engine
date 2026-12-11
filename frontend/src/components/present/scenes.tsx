import type { ReactNode } from "react";
import { ArrowRight, BadgeCheck, CircleDashed, Quote } from "lucide-react";
import type { DeckData } from "./types";
import { domainColor } from "@/lib/colors";
import { SCOPE_META } from "@/lib/status";
import { fmt } from "@/lib/utils";

export interface Scene {
  id: string;
  n: number;
  title: string;
  kicker: string;
  notes: string;
  /** true when the scene can only be shown with genuine engine plans */
  needsPlans?: boolean;
  render: (d: DeckData) => ReactNode;
}

function Big({ v, l, c }: { v: ReactNode; l: ReactNode; c?: string }) {
  return (
    <div>
      <div className="num text-5xl font-medium tracking-tight text-fg lg:text-6xl" style={c ? { color: c } : undefined}>{v}</div>
      <div className="mt-2 text-base text-muted">{l}</div>
    </div>
  );
}
function Bars({ rows, unit }: { rows: { id: string; name: string; v: number; req?: boolean }[]; unit: string }) {
  const max = Math.max(...rows.map((r) => r.v));
  return (
    <ul className="space-y-3">
      {rows.map((r) => (
        <li key={r.id}>
          <div className="mb-1 flex justify-between text-base"><span className="flex items-center gap-2 text-fg-2"><span className="size-2.5 rounded-sm" style={{ background: domainColor(r.id, r.req) }} />{r.name}</span><span className="num text-muted">{fmt.int(r.v)} {unit}</span></div>
          <div className="h-2 rounded-full bg-surface-3"><div className="h-full rounded-full" style={{ width: `${(r.v / max) * 100}%`, background: domainColor(r.id, r.req) }} /></div>
        </li>
      ))}
    </ul>
  );
}

export const SCENES: Scene[] = [
  {
    id: "problem",
    n: 1,
    kicker: "Workforce Taxonomy Engine",
    title: "What skills does an initiative actually need?",
    notes: "Open with the planning problem: leaders describe initiatives in plain language, but hiring and training need concrete skills. We answer it from evidence in real postings, not from a generic framework.",
    render: (d) => (
      <div className="grid items-end gap-12 lg:grid-cols-[1.4fr_1fr]">
        <p className="max-w-2xl text-2xl leading-relaxed text-fg-2">
          We read <span className="text-fg">{d.counts.postings} job postings</span>, extracted every skill and duty <span className="text-fg">with a verbatim quote</span>, organised them into taxonomies,
          and linked tasks to the skills they need — so an initiative can be traced to concrete, evidenced requirements.
        </p>
        <div className="flex items-center gap-3 text-lg text-muted">
          <span className="rounded-lg border border-initiative/40 bg-initiative/10 px-3 py-2 text-initiative">Initiative</span><ArrowRight />
          <span className="rounded-lg border border-task/40 bg-task/10 px-3 py-2 text-task">Tasks</span><ArrowRight />
          <span className="rounded-lg border border-skill/40 bg-skill/10 px-3 py-2 text-skill">Skills</span>
        </div>
      </div>
    ),
  },
  {
    id: "corpus",
    n: 2,
    kicker: "Evidence first",
    title: "Every statement is grounded in a posting",
    notes: "Gemini extracts skills; Claude extracts duties and a second model verifies them. The grounding check found every quote in the source text. Masking removed contact details.",
    render: (d) => (
      <div className="grid gap-12 sm:grid-cols-2 lg:grid-cols-4">
        <Big v={fmt.int(d.counts.skillMentions)} l={`skill mentions → ${fmt.int(d.counts.uniqueSkillStatements)} unique`} c="var(--skill)" />
        <Big v={fmt.int(d.counts.taskStatements)} l="verified duty statements" c="var(--task)" />
        <Big v={fmt.pct0((d.grounding.task ?? NaN) / (d.grounding.taskTotal ?? NaN))} l="of duty quotes found exactly" c="var(--verified)" />
        <Big v={fmt.int(d.counts.jobFamilies)} l="job families, ~21 postings each" />
      </div>
    ),
  },
  {
    id: "skills",
    n: 3,
    kicker: "Skill taxonomy",
    title: `${127} skill topics in ${30} groups and ${7} domains`,
    notes: "Leiden clustering on Qwen3 embeddings. Topics are named and quality-rated; two requirement topics (degrees, licences) are kept for browsing but excluded from plans. 93.8% of statements have a close ESCO neighbour.",
    render: (d) => (
      <div className="grid gap-12 lg:grid-cols-[1.3fr_1fr]">
        <Bars rows={d.skillDomains.map((x) => ({ id: x.id, name: x.name, v: x.statements, req: x.req }))} unit="statements" />
        <div className="space-y-6">
          <Big v={fmt.pct(d.esco)} l="weighted ESCO coverage (cos ≥ 0.7)" c="var(--skill)" />
          <div className="space-y-2">
            {d.skillExamples.map((s) => <div key={s.name} className="glass rounded-2xl px-4 py-2.5"><div className="text-base text-fg">{s.name}</div><div className="text-sm text-faint">{s.group} · {s.size} statements</div></div>)}
          </div>
        </div>
      </div>
    ),
  },
  {
    id: "tasks",
    n: 4,
    kicker: "Task taxonomy",
    title: "70 task topics describe what the work is",
    notes: "Duties cluster into 70 topics in 21 groups. Tasks are the bridge: an initiative is matched to tasks first, then to the skills those tasks require.",
    render: (d) => (
      <div className="grid gap-12 lg:grid-cols-[1.3fr_1fr]">
        <Bars rows={d.taskDomains.map((x) => ({ id: x.id, name: x.name, v: x.statements }))} unit="statements" />
        <div className="space-y-2">
          {d.taskExamples.map((t) => <div key={t.id} className="glass rounded-2xl px-4 py-2.5"><div className="text-base text-fg">{t.name}</div><div className="num text-sm text-faint">{t.id} · {t.group} · {t.size}</div></div>)}
        </div>
      </div>
    ),
  },
  {
    id: "relationships",
    n: 5,
    kicker: "Task → skill",
    title: "Meaning and co-occurrence, blended",
    notes: "Each of the 8,890 pairs has a semantic score and a co-occurrence score; the engine blends them with equal weight after rescaling. Co-occurrence rewards pairs that really appear together in postings.",
    render: (d) => (
      <table className="w-full text-lg">
        <thead><tr className="text-left text-sm text-faint"><th className="pb-3 font-semibold">Task</th><th className="pb-3 font-semibold">Skill</th><th className="pb-3 text-right font-semibold">Semantic</th><th className="pb-3 text-right font-semibold">Co-occ.</th><th className="pb-3 text-right font-semibold">Shared</th><th className="pb-3 text-right font-semibold">Affinity</th></tr></thead>
        <tbody>
          {d.pairs.map((p) => (
            <tr key={p.task + p.skill} className="border-t border-border">
              <td className="py-3 pr-4 text-task">{p.task}</td><td className="py-3 pr-4 text-skill">{p.skill}</td>
              <td className="num py-3 text-right text-muted">{fmt.score(p.semantic)}</td><td className="num py-3 text-right text-muted">{fmt.score(p.cooccurrence)}</td><td className="num py-3 text-right text-muted">{p.shared}</td><td className="num py-3 text-right text-fg">{fmt.score(p.affinity)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    ),
  },
  {
    id: "evaluation",
    n: 6,
    kicker: "Does it work?",
    title: "Measured, with intervals, against baselines",
    notes: "Extraction: the selected Gemini prompt beats Rule + NLP clearly, with non-overlapping intervals. Clustering: Leiden topics are far more stable under resampling than k-means at similar silhouette.",
    render: (d) => (
      <div className="grid gap-12 lg:grid-cols-2">
        <div>
          <div className="mb-4 text-sm font-medium text-faint">Skill extraction F1 · semantic match</div>
          <ul className="space-y-3">
            {d.extraction.map((e) => (
              <li key={e.method} className="grid grid-cols-[1fr_200px_64px] items-center gap-4 text-base">
                <span className={e.selected ? "text-fg" : "text-muted"}>{e.method}</span>
                <span className="h-2.5 rounded-full bg-surface-3"><span className="block h-full rounded-full" style={{ width: `${e.f1 * 100}%`, background: e.selected ? "var(--accent)" : "var(--border-strong)" }} /></span>
                <span className="num text-right text-fg">{fmt.score(e.f1)}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <div className="mb-4 text-sm font-medium text-faint">Topic stability (ARI) · skills</div>
          <div className="grid grid-cols-2 gap-8">
            {d.clustering.map((c) => <Big key={c.method} v={fmt.score(c.ari)} l={`${c.method} · silhouette ${fmt.score(c.silhouette)}`} c={c.method === "Leiden" ? "var(--accent)" : undefined} />)}
          </div>
        </div>
      </div>
    ),
  },
  {
    id: "planning",
    n: 7,
    kicker: "Initiative planning",
    title: "From an initiative to tasks and skills",
    needsPlans: true,
    notes: "Only shown when genuine plan outputs are available. Without full plans, this scene shows a recorded gold-set evaluation output and says so on screen.",
    render: (d) =>
      d.recordedExample ? (
        <div className="space-y-6">
          <div className="flex items-start gap-3 rounded-xl border border-initiative/40 bg-initiative/[0.07] px-5 py-4 text-xl text-fg"><Quote className="mt-1 size-5 shrink-0 text-initiative" />{d.recordedExample.text}</div>
          <div className="grid gap-8 lg:grid-cols-2">
            <div><div className="mb-2 text-sm font-medium text-task">Top tasks</div>{d.recordedExample.tasks.map((t, i) => <div key={t} className="border-t border-border py-2 text-lg text-fg-2"><span className="num mr-3 text-faint">{i + 1}</span>{t}</div>)}</div>
            <div><div className="mb-2 text-sm font-medium text-skill">Top skills</div>{d.recordedExample.skills.map((t, i) => <div key={t} className="border-t border-border py-2 text-lg text-fg-2"><span className="num mr-3 text-faint">{i + 1}</span>{t}</div>)}</div>
          </div>
          {!d.fullPlansAvailable && <div className="text-sm text-partial">Recorded evaluation output ({d.recordedExample.id}) — not a complete plan. Top task score {fmt.score(d.recordedExample.score)}.</div>}
        </div>
      ) : null,
  },
  {
    id: "scope",
    n: 8,
    kicker: "Knowing what it doesn't know",
    title: "Scope detection flags work the postings don't cover",
    notes: "If no top-5 task reaches the weak-match threshold, the initiative is out of scope; one task means partial. On 30 held-out test initiatives the top score separates in- from out-of-scope with AUC 0.96.",
    render: (d) => (
      <div className="grid gap-12 lg:grid-cols-[1fr_1.3fr]">
        <div className="grid grid-cols-2 gap-8">
          <Big v={fmt.score(d.scope.auc)} l="AUC, held-out test set" c="var(--initiative)" />
          <Big v={fmt.pct(d.scope.threeWay)} l="3-way accuracy" />
          <Big v={fmt.pct(d.scope.inOut)} l="in vs out accuracy" />
          <Big v={fmt.pct(d.scope.outCaught)} l="out-of-scope caught" />
        </div>
        <ul className="space-y-3">
          {d.scope.examples.map((e) => (
            <li key={e.text} className="glass rounded-2xl px-4 py-3">
              <div className="flex items-center justify-between gap-4"><span className="text-base text-fg">{e.text}</span><span className="num shrink-0 text-sm" style={{ color: `var(--${SCOPE_META[e.status].tone})` }}>{SCOPE_META[e.status].glyph} {SCOPE_META[e.status].label}</span></div>
              <div className="num mt-1 text-sm text-faint">top score {fmt.score(e.score)} vs threshold {d.scope.threshold} · {e.topTask}</div>
            </li>
          ))}
        </ul>
      </div>
    ),
  },
  {
    id: "insight",
    n: 9,
    kicker: "Beyond planning",
    title: "Skills reveal seniority — and the path between levels",
    notes: "Skill topics alone separate junior from senior postings with about 80% accuracy. Strategy and leadership topics are the strongest senior signals; the mobility view shows which skills juniors would need to grow into.",
    render: (d) => (
      <div className="grid gap-12 lg:grid-cols-[1fr_1.2fr]">
        <div className="grid grid-cols-1 gap-8">
          <Big v={fmt.pct(d.seniority.jsAccuracy)} l="junior vs senior, from skills alone" c="var(--skill)" />
          <Big v={fmt.pct(d.seniority.threeBand)} l={`three bands (title keywords: ${fmt.pct(d.seniority.title)})`} />
        </div>
        <div>
          <div className="mb-3 text-sm font-medium text-faint">Strongest senior signals (lift)</div>
          {d.seniority.topSenior.map((s) => <div key={s.skill} className="flex justify-between border-t border-border py-2.5 text-lg"><span className="text-fg-2">{s.skill}</span><span className="num text-fg">{fmt.lift(s.lift)}</span></div>)}
        </div>
      </div>
    ),
  },
  {
    id: "limits",
    n: 10,
    kicker: "Honest boundaries",
    title: "What this build does — and does not — claim",
    notes: "Close on limitations: partly covered initiatives are the weak spot (2 of 8); live planning needs the GPU job running; samples per family are small. Then invite questions and offer the live interface.",
    render: (d) => (
      <div className="grid gap-12 lg:grid-cols-2">
        <ul className="space-y-4 text-lg">
          {["Taxonomies, relationships and evidence for all 400 postings", "Full plans for 67 initiatives, served from Supabase", "Live plans for any new initiative on an Explorer GPU", "Gold labels, flagged topics and sampled duties checked by a person", "Every number traceable to a committed artifact and checksum"].map((t) => (
            <li key={t} className="flex gap-3 text-fg-2"><BadgeCheck className="mt-1 size-5 shrink-0 text-verified" />{t}</li>
          ))}
        </ul>
        <ul className="space-y-4 text-lg">
          {d.missing.map((m) => <li key={m.id} className="flex gap-3 text-muted"><CircleDashed className="mt-1 size-5 shrink-0 text-faint" />{m.detail}</li>)}
        </ul>
      </div>
    ),
  },
];

export const SEQUENCES = {
  "5": { label: "5-minute", scenes: ["problem", "corpus", "skills", "relationships", "evaluation", "planning", "scope", "limits"] },
  "10": { label: "10-minute", scenes: SCENES.map((s) => s.id) },
} as const;
export type SeqKey = keyof typeof SEQUENCES;
