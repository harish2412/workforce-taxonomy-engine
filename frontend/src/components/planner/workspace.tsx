"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowUp, Library, Loader2, PlugZap, Square } from "lucide-react";
import type { CanonicalPlan } from "@/schemas/plan";
import type { Example, PlannerRef } from "./types";
import { RecordedResult } from "./recorded-result";
import { PlanResult } from "./plan-result";
import { useIntegrationStatus } from "@/components/shell/use-status";
import { Card, CardBody } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { SearchInput } from "@/components/ui/input";
import { Kbd } from "@/components/ui/misc";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/dialog";
import { ErrorState, IntegrationPending } from "@/components/common/states";
import { InfoTip } from "@/components/common/page";
import { SCOPE_META } from "@/lib/status";
import { normalize, search } from "@/lib/search";
import { cn } from "@/lib/utils";

type Result =
  | { kind: "recorded"; ex: Example }
  | { kind: "plan"; plan: CanonicalPlan }
  | { kind: "pending"; text: string; tried: string[] }
  | { kind: "error"; message: string; text: string };

type Src = "all" | "demo" | "gold set" | "test set";

export function PlannerWorkspace({ examples, refd }: { examples: Example[]; refd: PlannerRef }) {
  const sp = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const status = useIntegrationStatus();
  const initial = examples.find((e) => e.id === sp.get("example")) ?? null;
  const [text, setText] = useState(initial?.text ?? "");
  const [result, setResult] = useState<Result | null>(initial ? { kind: "recorded", ex: initial } : null);
  const [busy, setBusy] = useState<null | "supabase" | "live">(null);
  const [browse, setBrowse] = useState(false);
  const [src, setSrc] = useState<Src>("all");
  const [filter, setFilter] = useState("");
  const abort = useRef<AbortController | null>(null);
  const resultsRef = useRef<HTMLDivElement>(null);
  const reveal = () => requestAnimationFrame(() => resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  const byText = useMemo(() => new Map(examples.map((e) => [normalize(e.text), e])), [examples]);

  /** A few short recorded initiatives with complete evaluation outputs, one per expected scope status where possible. */
  const suggestions = useMemo(() => {
    const ok = examples.filter((e) => e.evaluation && e.scope?.correct !== false && e.text.length < 90);
    const pick: Example[] = [];
    for (const st of ["supported", "partial"] as const) {
      const e = ok.find((x) => x.scope?.predictedStatus === st && !pick.includes(x));
      if (e) pick.push(e);
    }
    for (const e of ok) if (pick.length < 2 && !pick.includes(e)) pick.push(e);
    const out = examples.find((e) => e.scope?.predictedStatus === "out_of_scope" && e.scope.correct && e.text.length < 80);
    if (out) pick.push(out);
    return pick;
  }, [examples]);

  const shown = useMemo(() => {
    const n = normalize(filter);
    return examples.filter((e) => (src === "all" || e.source === src) && (!n || normalize(e.text).includes(n)));
  }, [examples, src, filter]);

  const pick = (e: Example) => {
    abort.current?.abort();
    setText(e.text);
    setBrowse(false);
    setResult({ kind: "recorded", ex: e });
    router.replace(`${pathname}?example=${encodeURIComponent(e.id)}`, { scroll: false });
    reveal();
    // Supabase holds the complete plan for every example, so swap it in when it is configured.
    if (status.data?.supabase.configured) void upgrade(e.text);
  };

  const upgrade = async (t: string) => {
    const ac = new AbortController();
    abort.current = ac;
    try {
      const r = await fetch(`/api/supabase/initiative?text=${encodeURIComponent(t)}`, { signal: ac.signal });
      const j = (await r.json()) as { ok: boolean; data?: CanonicalPlan };
      if (j.ok && j.data && !ac.signal.aborted) setResult({ kind: "plan", plan: j.data });
    } catch {
      // keep the recorded output when Supabase cannot be reached
    }
  };

  // A deep link (?example=G01) starts on the recorded output; upgrade it once Supabase reports in.
  const sbReady = status.data?.supabase.configured;
  useEffect(() => {
    if (initial && sbReady) void upgrade(initial.text);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sbReady]);

  const run = async () => {
    const t = text.trim();
    if (t.length < 3) return;
    abort.current?.abort();
    const match = byText.get(normalize(t));
    if (match) return pick(match);
    router.replace(pathname, { scroll: false });
    const tried: string[] = [];
    const ac = new AbortController();
    abort.current = ac;
    try {
      if (status.data?.supabase.configured) {
        setBusy("supabase");
        tried.push("supabase");
        const r = await fetch(`/api/supabase/initiative?text=${encodeURIComponent(t)}`, { signal: ac.signal });
        const j = (await r.json()) as { ok: boolean; data?: CanonicalPlan; reason?: string; message?: string };
        if (j.ok && j.data) return setResult({ kind: "plan", plan: j.data });
      }
      if (status.data?.live.configured) {
        setBusy("live");
        tried.push("live");
        const r = await fetch("/api/live/plan", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ initiative: t }), signal: ac.signal });
        const j = (await r.json()) as { ok: boolean; data?: CanonicalPlan; error?: { message: string } };
        if (j.ok && j.data) return setResult({ kind: "plan", plan: j.data });
        return setResult({ kind: "error", text: t, message: j.error?.message ?? "The live API did not return a plan." });
      }
      setResult({ kind: "pending", text: t, tried });
      reveal();
    } catch (e) {
      if ((e as Error).name !== "AbortError") setResult({ kind: "error", text: t, message: (e as Error).message });
    } finally {
      setBusy(null);
    }
  };

  const similar = useMemo(() => {
    if (result?.kind !== "pending") return [];
    const items = examples.filter((e) => e.evaluation || e.scope).map((e) => ({ id: e.id, type: "initiative" as const, title: e.text, href: "" }));
    return search(items, result.text.split(/\s+/).filter((w) => w.length > 3).slice(0, 4).join(" "), 4).map((i) => examples.find((e) => e.id === i.id)!);
  }, [result, examples]);

  const liveOn = status.data?.live.configured;
  const sbOn = status.data?.supabase.configured;
  const can = text.trim().length >= 3;

  return (
    <div>
      <div className="mx-auto max-w-[860px]">
        <div className="glass-strong rounded-[30px] p-2 transition-shadow duration-300 focus-within:shadow-[0_0_0_4px_color-mix(in_oklab,var(--ring)_22%,transparent),var(--shadow-lg)]">
          <label htmlFor="initiative" className="sr-only">Describe an initiative</label>
          <textarea
            id="initiative"
            rows={3}
            value={text}
            maxLength={500}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => (e.metaKey || e.ctrlKey) && e.key === "Enter" && void run()}
            placeholder="Describe an initiative, for example: migrate our on-prem servers to AWS and set up monitoring"
            className="block w-full resize-none bg-transparent px-5 pt-4 pb-2 text-[18px] leading-relaxed text-fg outline-none placeholder:text-faint"
          />
          <div className="flex items-center gap-2 px-3 pb-1.5">
            <span className="inline-flex items-center gap-2 text-xs text-muted">
              <span className={cn("size-1.5 rounded-full", liveOn || sbOn ? "bg-verified" : "bg-unavailable")} />
              {liveOn ? "Live API configured" : sbOn ? "Supabase cache configured" : "Recorded outputs only · live planning off"}
              <InfoTip>
                {examples.length} recorded initiatives show genuine evaluation outputs. New text is planned only when the live API (GPU) or a Supabase cache is configured; LLM decomposition is always requested off (use_llm: false), matching the evaluated configuration.
              </InfoTip>
            </span>
            <div className="ml-auto flex items-center gap-2">
              {busy ? (
                <>
                  <span className="hidden items-center gap-1.5 text-xs text-muted sm:inline-flex"><Loader2 className="size-3.5 animate-spin" />{busy === "live" ? "Asking the live API…" : "Looking up Supabase…"}</span>
                  <Button variant="secondary" onClick={() => (abort.current?.abort(), setBusy(null))}><Square /> Cancel</Button>
                </>
              ) : (
                <>
                  <span className="hidden items-center gap-1 text-2xs text-faint sm:flex"><Kbd>⌘</Kbd><Kbd>↵</Kbd></span>
                  <Button variant="primary" size="lg" className="h-10 px-5" onClick={() => void run()} disabled={!can}>
                    Plan initiative <ArrowUp />
                  </Button>
                </>
              )}
            </div>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
          {suggestions.map((e) => {
            const sel = result?.kind === "recorded" && result.ex.id === e.id;
            return (
              <button
                key={e.id}
                type="button"
                onClick={() => pick(e)}
                aria-pressed={sel}
                className={cn("max-w-full truncate rounded-full border px-4 py-2 text-[13px] transition-[background,color,border] duration-200", sel ? "border-accent/50 bg-accent/12 text-fg" : "border-border bg-surface-2 text-fg-2 backdrop-blur-md hover:border-border-strong hover:text-fg")}
              >
                {e.text}
              </button>
            );
          })}
          <button type="button" onClick={() => setBrowse(true)} className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-[13px] text-muted transition-colors hover:text-fg">
            <Library className="size-3.5" /> Browse all {examples.length}
          </button>
        </div>
      </div>

      <div ref={resultsRef} className="mx-auto mt-14 max-w-[1180px] min-w-0 scroll-mt-24">
        {result?.kind === "recorded" && <RecordedResult key={result.ex.id} ex={result.ex} refd={refd} />}
        {result?.kind === "plan" && <PlanResult plan={result.plan} refd={refd} />}
        {result?.kind === "error" && (
          <Card className="mx-auto max-w-[860px]">
            <ErrorState title="The live API could not plan this initiative" action={<Button onClick={() => void run()}>Retry</Button>}>{result.message}</ErrorState>
          </Card>
        )}
        {result?.kind === "pending" && (
          <div className="rise mx-auto max-w-[860px] space-y-4">
            <Card>
              <IntegrationPending title="Live planning is integration-pending">
                “{result.text}” is not one of the {examples.length} recorded initiatives.{" "}
                {result.tried.includes("supabase") ? "Supabase has no cached row for it. " : ""}
                Planning new text means embedding it with Qwen3-Embedding-8B, which the existing API does only on a CUDA GPU. Set <code>LIVE_API_URL</code> to a running <code>src/api.py</code> on a GPU node to enable it.
              </IntegrationPending>
            </Card>
            <Card>
              <CardBody className="pt-5">
                <div className="mb-1 text-[14px] font-medium text-fg">Recorded initiatives with similar wording</div>
                <p className="mb-3 text-xs text-muted">A lexical match on the text — not a semantic or engine result.</p>
                {similar.length ? (
                  <ul className="space-y-1">
                    {similar.map((e) => (
                      <li key={e.id}><button onClick={() => pick(e)} className="w-full rounded-xl px-3 py-2 text-left text-[13px] text-fg-2 hover:bg-surface-3 hover:text-fg">{e.text}</button></li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-faint">No recorded initiative shares wording with this text.</p>
                )}
              </CardBody>
            </Card>
          </div>
        )}
        {!result && (
          <p className="flex items-center justify-center gap-2 text-center text-[13px] text-faint">
            <PlugZap className="size-3.5" /> Choose an example to see a recorded engine output, or describe your own initiative.
          </p>
        )}
      </div>

      <Sheet open={browse} onOpenChange={setBrowse} title="Recorded initiatives" width={480}>
        <div className="space-y-3 px-5 pb-3">
          <Segmented<Src> label="Source" value={src} onChange={setSrc} className="w-full [&>button]:flex-1" options={[{ value: "all", label: "All" }, { value: "demo", label: "Demo" }, { value: "gold set", label: "Gold" }, { value: "test set", label: "Test" }]} />
          <SearchInput value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter initiatives" aria-label="Filter initiatives" />
        </div>
        <ul className="px-2.5 pb-4">
          {shown.map((e) => {
            const st = e.scope?.predictedStatus;
            const sel = result?.kind === "recorded" && result.ex.id === e.id;
            return (
              <li key={e.id}>
                <button type="button" onClick={() => pick(e)} aria-pressed={sel} className={cn("group flex w-full gap-3 rounded-2xl px-3 py-2.5 text-left", sel ? "bg-accent/12" : "hover:bg-surface-3")}>
                  <span className="mt-0.5 w-3 text-center text-xs" style={{ color: st ? `var(--${SCOPE_META[st].tone})` : "var(--faint)" }} aria-label={st ? SCOPE_META[st].label : "no recorded status"}>{st ? SCOPE_META[st].glyph : "–"}</span>
                  <span className="min-w-0 flex-1">
                    <span className="line-clamp-2 text-[13px] leading-snug text-fg-2 group-hover:text-fg">{e.text}</span>
                    <span className="mt-0.5 block text-2xs text-faint">{e.source} · {e.evaluation ? "evaluation output" : e.scope ? "scope output" : "text only"}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      </Sheet>
    </div>
  );
}
