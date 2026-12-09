"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { Crosshair, MapPin, Building2, Briefcase } from "lucide-react";
import type { PostingDetail } from "@/schemas/snapshot";
import { HighlightedText, type Layer } from "@/components/common/highlighted-text";
import { Card, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { SearchInput } from "@/components/ui/input";
import { Switch, SectionLabel } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { InfoTip } from "@/components/common/page";
import { findAll, type Annotation } from "@/lib/highlight";
import { cn, fmt } from "@/lib/utils";

const LAYERS: Record<"task" | "skill" | "rule", Layer> = {
  task: { kind: "task", color: "var(--task)", label: "Duties (Claude, verified)" },
  skill: { kind: "skill", color: "var(--skill)", label: "Skills (Gemini)" },
  rule: { kind: "rule", color: "var(--semantic)", label: "Rule + NLP baseline" },
};

export function PostingView({ p, skillNames, taskNames }: { p: PostingDetail; skillNames: Record<string, string>; taskNames: Record<string, string> }) {
  const sp = useSearchParams();
  const [on, setOn] = useState({ task: true, skill: true, rule: false });
  const [active, setActive] = useState<string | null>(null);
  const [tab, setTab] = useState<"skills" | "tasks" | "rule">(sp.get("task") || sp.get("taskTopic") ? "tasks" : "skills");
  const [q, setQ] = useState("");
  const docRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  const anns: Annotation[] = useMemo(() => {
    const a: Annotation[] = [];
    for (const s of p.skills) if (s.span) a.push({ id: s.id, start: s.span[0], end: s.span[1], kind: "skill" });
    for (const t of p.tasks) if (t.span) a.push({ id: t.id, start: t.span[0], end: t.span[1], kind: "task" });
    for (const r of p.rule) if (r.span) a.push({ id: r.id, start: r.span[0], end: r.span[1], kind: "rule" });
    return a;
  }, [p]);
  const layers = useMemo(() => (["task", "skill", "rule"] as const).filter((k) => on[k]).map((k) => LAYERS[k]), [on]);
  const found = useMemo(() => findAll(p.description, q), [p.description, q]);

  const focus = (id: string, from: "doc" | "list") => {
    setActive(id);
    const el = from === "list" ? docRef.current?.querySelector(`[data-ann="${CSS.escape(id)}"]`) : listRef.current?.querySelector(`[data-item="${CSS.escape(id)}"]`);
    el?.scrollIntoView({ block: "center", behavior: "smooth" });
    if (from === "doc") {
      if (id.startsWith("TSK_")) setTab("tasks");
      else if (id.startsWith("GEM_")) setTab("skills");
      else setTab("rule");
    }
  };

  // Deep links: ?skill=<topic> / ?taskTopic=<OT..> / ?task=<statement>
  useEffect(() => {
    const skill = sp.get("skill");
    const tt = sp.get("taskTopic");
    const t = sp.get("task");
    const target = t ? p.tasks.find((x) => x.id === t || x.taskId === t) : tt ? p.tasks.find((x) => x.taskId === tt) : skill ? p.skills.find((x) => String(x.topic) === skill) : undefined;
    if (target) setTimeout(() => focus(target.id, "list"), 350);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const skillGroups = useMemo(() => groupBy(p.skills, (s) => String(s.topic)), [p.skills]);
  const taskGroups = useMemo(() => groupBy(p.tasks, (t) => t.taskId), [p.tasks]);
  const unlocated = { skill: p.skills.filter((s) => !s.span).length, task: p.tasks.filter((t) => !t.span).length, rule: p.rule.filter((r) => !r.span).length };
  const sen = p.seniority;

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
      <Card className="min-w-0 overflow-hidden">
        <div className="border-b border-border px-5 pt-4 pb-3.5">
          <h1 className="text-xl font-semibold tracking-tight text-fg">{p.title}</h1>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
            {p.company && <span className="inline-flex items-center gap-1.5"><Building2 className="size-3.5" />{p.company}</span>}
            {p.location && <span className="inline-flex items-center gap-1.5"><MapPin className="size-3.5" />{p.location}</span>}
            <span className="inline-flex items-center gap-1.5"><Briefcase className="size-3.5" />{p.family}{p.familySource ? <span className="text-faint">(from {p.familySource})</span> : null}</span>
            <span>{p.experienceLevel}{p.workType ? ` · ${p.workType}` : ""}</span>
            <span className="num text-faint">#{p.jobId}</span>
          </div>
        </div>
        <div className="sticky top-12 z-10 flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-border bg-surface/95 px-5 py-2 backdrop-blur">
          {(["task", "skill", "rule"] as const).map((k) => (
            <Switch key={k} checked={on[k]} onChange={(v) => setOn((o) => ({ ...o, [k]: v }))} label={<span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: LAYERS[k].color }} />{LAYERS[k].label}</span> } />
          ))}
          <SearchInput value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find in posting…" className="ml-auto w-48" aria-label="Find in posting" />
          {q.length >= 2 && <span className="num text-2xs text-muted">{found.length} found</span>}
        </div>
        <div ref={docRef} className="max-h-[calc(100dvh-15rem)] overflow-y-auto px-5 py-4">
          <HighlightedText text={p.description} annotations={anns} layers={layers} active={active} onSelect={(id) => focus(id, "doc")} find={found} />
        </div>
      </Card>

      <div className="space-y-4">
        {sen && (
          <Card>
            <CardHeader
              title="Predicted seniority"
              description={`From ${sen.nSkillTopics} skill topics in this posting${sen.crossValidated ? " · out-of-fold prediction" : ""}`}
              actions={<InfoTip>Logistic model over skill-topic presence (outputs/seniority/predictions.csv). Stated level: {p.experienceLevel}. Predictions are probabilistic, not a judgement of the role.</InfoTip>}
            />
            <div className="px-4 py-3">
              <div className="flex h-2 overflow-hidden rounded-full">
                <div style={{ width: `${sen.pJunior * 100}%`, background: "var(--d1)" }} />
                <div style={{ width: `${sen.pMid * 100}%`, background: "var(--d4)" }} className="border-l-2 border-surface" />
                <div style={{ width: `${sen.pSenior * 100}%`, background: "var(--d2)" }} className="border-l-2 border-surface" />
              </div>
              <div className="mt-2 grid grid-cols-3 text-xs">
                {[
                  ["Junior", sen.pJunior, "var(--d1)"],
                  ["Mid", sen.pMid, "var(--d4)"],
                  ["Senior", sen.pSenior, "var(--d2)"],
                ].map(([l, v, c]) => (
                  <div key={l as string} className={cn("flex items-center gap-1.5", sen.predicted === l && "font-medium text-fg")}>
                    <span className="size-2 rounded-sm" style={{ background: c as string }} />
                    {l as string} <span className="num text-muted">{fmt.pct0(v)}</span>
                  </div>
                ))}
              </div>
            </div>
          </Card>
        )}
        <Card className="overflow-hidden">
          <Tabs value={tab} onValueChange={(v) => setTab(v as typeof tab)}>
            <div className="border-b border-border px-3 py-2">
              <TabsList className="w-full">
                <TabsTrigger value="skills" className="flex-1">Skills <span className="num text-muted">{p.skills.length}</span></TabsTrigger>
                <TabsTrigger value="tasks" className="flex-1">Duties <span className="num text-muted">{p.tasks.length}</span></TabsTrigger>
                <TabsTrigger value="rule" className="flex-1">Rule+NLP <span className="num text-muted">{p.rule.length}</span></TabsTrigger>
              </TabsList>
            </div>
            <div ref={listRef} className="max-h-[calc(100dvh-22rem)] overflow-y-auto">
              <TabsContent value="skills" className="divide-y divide-border">
                {skillGroups.map(([topic, items]) => (
                  <div key={topic} className="px-3 py-2.5">
                    <Link href={topic === "-1" ? "/taxonomy/skills" : `/taxonomy/skills/${topic}`} className="mb-1 flex items-center gap-1.5 text-2xs font-semibold text-skill hover:underline">
                      {topic === "-1" ? "Unassigned (noise)" : (skillNames[topic] ?? `topic ${topic}`)}
                    </Link>
                    <ul className="space-y-0.5">
                      {items.map((s) => (
                        <Item key={s.id} id={s.id} active={active === s.id} onClick={() => focus(s.id, "list")} located={!!s.span} title={s.text} quote={s.quote} meta={[s.category, s.section].filter(Boolean).join(" · ")} />
                      ))}
                    </ul>
                  </div>
                ))}
              </TabsContent>
              <TabsContent value="tasks" className="divide-y divide-border">
                {taskGroups.map(([tid, items]) => (
                  <div key={tid} className="px-3 py-2.5">
                    <Link href={`/taxonomy/tasks/${tid}`} className="mb-1 flex items-center gap-1.5 text-2xs font-semibold text-task hover:underline">
                      <span className="num">{tid}</span> {taskNames[tid]}
                    </Link>
                    <ul className="space-y-0.5">
                      {items.map((t) => (
                        <Item key={t.id} id={t.id} active={active === t.id} onClick={() => focus(t.id, "list")} located={!!t.span} title={t.text} quote={t.quote} meta={[t.membership, t.grounding && `grounding: ${t.grounding}`].filter(Boolean).join(" · ")} />
                      ))}
                    </ul>
                  </div>
                ))}
              </TabsContent>
              <TabsContent value="rule">
                <p className="border-b border-border px-3 py-2 text-2xs leading-relaxed text-faint">
                  Rule + NLP v2.1 (trigger phrases and noun chunks) is the comparison baseline. Turn on its layer to see it in the text.
                </p>
                <ul className="space-y-0.5 px-3 py-2">
                  {p.rule.map((r) => (
                    <Item key={r.id} id={r.id} active={active === r.id} onClick={() => (setOn((o) => ({ ...o, rule: true })), focus(r.id, "list"))} located={!!r.span} title={r.text} meta={[r.method.replace("_", " "), r.trigger && `“${r.trigger}”`, r.confidence].filter(Boolean).join(" · ")} />
                  ))}
                </ul>
              </TabsContent>
            </div>
          </Tabs>
          {(unlocated.skill > 0 || unlocated.task > 0 || unlocated.rule > 0) && (
            <div className="border-t border-border px-3 py-2 text-2xs text-faint">
              Not located in text: {unlocated.skill} skill · {unlocated.task} duty · {unlocated.rule} rule spans (shown in lists, not highlighted).
            </div>
          )}
        </Card>
        <Card>
          <div className="px-4 py-3">
            <SectionLabel className="mb-2">Topics in this posting</SectionLabel>
            <div className="flex flex-wrap gap-1">
              {[...new Set(p.taskTopics)].map((t) => <Link key={t} href={`/taxonomy/tasks/${t}`}><Badge tone="task" className="hover:brightness-125">{taskNames[t] ?? t}</Badge></Link>)}
              {[...new Set(p.skillTopics)].map((s) => <Link key={s} href={`/taxonomy/skills/${s}`}><Badge tone="skill" className="hover:brightness-125">{skillNames[String(s)] ?? s}</Badge></Link>)}
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

function Item({ id, title, quote, meta, active, onClick, located }: { id: string; title: string; quote?: string; meta?: string; active: boolean; onClick: () => void; located: boolean }) {
  return (
    <li data-item={id}>
      <button type="button" onClick={onClick} aria-pressed={active} className={cn("group w-full rounded-md px-2 py-1.5 text-left", active ? "bg-accent/10 ring-1 ring-accent/40" : "hover:bg-surface-2")}>
        <span className="flex items-start gap-1.5">
          <span className="min-w-0 flex-1 text-xs leading-snug text-fg-2 group-hover:text-fg">{title}</span>
          {located ? <Crosshair className="mt-0.5 size-3 shrink-0 text-faint opacity-0 group-hover:opacity-100" /> : <span className="text-2xs text-faint">no span</span>}
        </span>
        {quote && quote.toLowerCase() !== title.toLowerCase() && <span className="mt-0.5 block truncate text-2xs text-faint italic">“{quote}”</span>}
        {meta && <span className="mt-0.5 block text-2xs text-faint">{meta}</span>}
      </button>
    </li>
  );
}

function groupBy<T>(xs: T[], key: (x: T) => string) {
  const m = new Map<string, T[]>();
  for (const x of xs) m.set(key(x), [...(m.get(key(x)) ?? []), x]);
  return [...m.entries()];
}
