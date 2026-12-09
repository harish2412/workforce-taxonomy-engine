"use client";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Maximize2, NotebookText, X } from "lucide-react";
import type { DeckData } from "./types";
import { SCENES, SEQUENCES, type SeqKey } from "./scenes";
import { Logo } from "@/components/shell/logo";
import { Kbd } from "@/components/ui/misc";
import { Segmented } from "@/components/ui/segmented";
import { cn } from "@/lib/utils";

export function Deck({ data }: { data: DeckData }) {
  const sp = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const reduce = useReducedMotion();
  const seq = (sp.get("seq") === "5" ? "5" : "10") as SeqKey;
  // Scene 7 needs genuine plans: skipped by default unless full plans exist; the presenter can opt in.
  const include7 = sp.get("planning") === "1" || (sp.get("planning") !== "0" && data.fullPlansAvailable);
  const scenes = useMemo(
    () => SEQUENCES[seq].scenes.map((id) => SCENES.find((s) => s.id === id)!).filter((s) => !s.needsPlans || (include7 && data.recordedExample)),
    [seq, include7, data.recordedExample],
  );
  const [i, setI] = useState(() => Math.max(0, Math.min(Number(sp.get("s") ?? 1) - 1, scenes.length - 1)));
  const [notes, setNotes] = useState(false);
  const [dir, setDir] = useState(1);
  const [start] = useState(() => Date.now());
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const idx = Math.min(i, scenes.length - 1);
  const scene = scenes[idx]!;

  const setParam = useCallback(
    (patch: Record<string, string | null>) => {
      const n = new URLSearchParams(sp.toString());
      for (const [k, v] of Object.entries(patch)) {
        if (v === null) n.delete(k);
        else n.set(k, v);
      }
      router.replace(`${pathname}?${n.toString()}`, { scroll: false });
    },
    [sp, router, pathname],
  );
  const go = useCallback(
    (d: number) => {
      setDir(d);
      setI((x) => {
        const nx = Math.max(0, Math.min(scenes.length - 1, Math.min(x, scenes.length - 1) + d));
        return nx;
      });
    },
    [scenes.length],
  );
  useEffect(() => {
    const n = new URLSearchParams(window.location.search);
    n.set("s", String(idx + 1));
    window.history.replaceState(null, "", `${pathname}?${n.toString()}`);
  }, [idx, pathname]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (["ArrowRight", "PageDown", " "].includes(e.key)) {
        e.preventDefault();
        go(1);
      } else if (["ArrowLeft", "PageUp"].includes(e.key)) {
        e.preventDefault();
        go(-1);
      } else if (e.key === "Home") {
        setDir(-1);
        setI(0);
      } else if (e.key === "End") {
        setDir(1);
        setI(scenes.length - 1);
      }
      else if (e.key.toLowerCase() === "n") setNotes((v) => !v);
      else if (e.key.toLowerCase() === "f") void document.documentElement.requestFullscreen?.().catch(() => {});
      else if (e.key === "Escape" && !document.fullscreenElement) router.push("/");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, router, scenes.length]);

  const elapsed = Math.floor((now - start) / 1000);
  const budget = seq === "5" ? 300 : 600;

  return (
    <div className="relative flex h-dvh flex-col overflow-hidden">
      
      <header className="relative z-10 flex h-20 items-center gap-4 px-6" data-print-hide>
        <Logo />
        <div className="glass-strong ml-auto flex items-center gap-1 rounded-full p-1.5">
          <Segmented label="Sequence" value={seq} onChange={(v) => (setParam({ seq: v, s: "1" }), setI(0))} options={[{ value: "5", label: "5 min" }, { value: "10", label: "10 min" }]} />
          <button onClick={() => setNotes((v) => !v)} aria-pressed={notes} className={cn("flex size-9 items-center justify-center rounded-full text-muted hover:bg-surface-3 hover:text-fg", notes && "bg-surface-3 text-fg")} aria-label="Speaker notes (N)"><NotebookText className="size-4" /></button>
          <button onClick={() => void document.documentElement.requestFullscreen?.().catch(() => {})} className="flex size-9 items-center justify-center rounded-full text-muted hover:bg-surface-3 hover:text-fg" aria-label="Full screen (F)"><Maximize2 className="size-4" /></button>
          <Link href="/" className="flex size-9 items-center justify-center rounded-full text-muted hover:bg-surface-3 hover:text-fg" aria-label="Exit presentation (Esc)"><X className="size-4" /></Link>
        </div>
      </header>

      <main className="relative z-10 flex min-h-0 flex-1 items-center px-8 sm:px-16 lg:px-24" aria-live="polite">
        <AnimatePresence mode="wait" custom={dir}>
          <motion.section
            key={scene.id}
            custom={dir}
            initial={reduce ? { opacity: 0 } : { opacity: 0, x: dir * 40 }}
            animate={{ opacity: 1, x: 0 }}
            exit={reduce ? { opacity: 0 } : { opacity: 0, x: dir * -40 }}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
            className="mx-auto w-full max-w-[1280px]"
            aria-roledescription="slide"
            aria-label={`Scene ${scene.n}: ${scene.title}`}
          >
            <div className="mb-4 flex items-center gap-3 text-[15px] font-medium text-accent">
              <span className="num text-faint">{String(scene.n).padStart(2, "0")}</span>
              {scene.kicker}
            </div>
            <h1 className="mb-12 max-w-4xl text-4xl leading-[1.06] font-semibold tracking-[-0.035em] text-fg lg:text-[56px]">{scene.title}</h1>
            {scene.render(data)}
          </motion.section>
        </AnimatePresence>
      </main>

      {notes && (
        <aside className="glass-strong relative z-10 mx-6 mb-3 rounded-[20px] px-5 py-3.5 text-sm leading-relaxed text-fg-2" data-print-hide>
          <span className="mr-2 text-xs font-medium text-faint">Notes</span>{scene.notes}
        </aside>
      )}

      <footer className="relative z-10 mx-6 mb-4 flex h-14 items-center gap-4 rounded-full px-4 glass-strong" data-print-hide>
        <button onClick={() => go(-1)} disabled={idx === 0} className="rounded-md p-1.5 text-muted hover:bg-surface-3 hover:text-fg disabled:opacity-30" aria-label="Previous scene"><ChevronLeft className="size-5" /></button>
        <div className="flex flex-1 gap-1.5" role="tablist" aria-label="Scenes">
          {scenes.map((s, k) => (
            <button key={s.id} role="tab" aria-selected={k === idx} aria-label={`Scene ${s.n}: ${s.title}`} title={s.title} onClick={() => (setDir(k > idx ? 1 : -1), setI(k))} className="group h-6 flex-1">
              <span className={cn("block h-1 rounded-full transition-colors", k < idx ? "bg-accent/60" : k === idx ? "bg-accent" : "bg-surface-3 group-hover:bg-border-strong")} />
            </button>
          ))}
        </div>
        <button onClick={() => go(1)} disabled={idx === scenes.length - 1} className="rounded-md p-1.5 text-muted hover:bg-surface-3 hover:text-fg disabled:opacity-30" aria-label="Next scene"><ChevronRight className="size-5" /></button>
        <span className="num w-28 text-right text-xs text-muted">{idx + 1} / {scenes.length} · <span className={elapsed > budget ? "text-partial" : ""}>{Math.floor(elapsed / 60)}:{String(elapsed % 60).padStart(2, "0")}</span></span>
        <span className="hidden items-center gap-1 text-2xs text-faint lg:flex"><Kbd>←</Kbd><Kbd>→</Kbd> <Kbd>N</Kbd> notes <Kbd>F</Kbd> full screen</span>
      </footer>
    </div>
  );
}
