"use client";
import { Command } from "cmdk";
import * as D from "@radix-ui/react-dialog";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useMemo, useState } from "react";
import { Boxes, CornerDownLeft, FileText, Folder, Layers, ListTree, Loader2, Moon, Presentation, Sun, Target } from "lucide-react";
import { NAV_ITEMS } from "./nav";
import { search, type SearchItem } from "@/lib/search";
import { Kbd } from "@/components/ui/misc";

const TYPE_META: Record<SearchItem["type"], { label: string; icon: typeof Boxes; color: string }> = {
  page: { label: "Pages", icon: FileText, color: "var(--muted)" },
  skill: { label: "Skill topics", icon: ListTree, color: "var(--skill)" },
  task: { label: "Task topics", icon: Boxes, color: "var(--task)" },
  domain: { label: "Domains", icon: Layers, color: "var(--muted)" },
  group: { label: "Groups", icon: Folder, color: "var(--muted)" },
  posting: { label: "Job postings", icon: FileText, color: "var(--muted)" },
  initiative: { label: "Example initiatives", icon: Target, color: "var(--initiative)" },
};
const ORDER: SearchItem["type"][] = ["page", "skill", "task", "group", "domain", "initiative", "posting"];

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (v: boolean) => void }) {
  const router = useRouter();
  const { resolvedTheme, setTheme } = useTheme();
  const [q, setQ] = useState("");
  const idx = useQuery({
    queryKey: ["search-index"],
    queryFn: async ({ signal }) => (await (await fetch("/api/search-index", { signal })).json()) as SearchItem[],
    enabled: open,
    staleTime: Infinity,
  });
  const results = useMemo(() => (idx.data ? search(idx.data, q, 60) : []), [idx.data, q]);
  const grouped = useMemo(() => {
    const m = new Map<SearchItem["type"], SearchItem[]>();
    for (const r of results) m.set(r.type, [...(m.get(r.type) ?? []), r].slice(0, 8));
    return ORDER.filter((t) => m.has(t)).map((t) => [t, m.get(t)!] as const);
  }, [results]);

  const go = (href: string) => {
    onOpenChange(false);
    setQ("");
    router.push(href);
  };

  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm" />
        <D.Content className="glass-raised fixed top-[14vh] left-1/2 z-50 w-[min(640px,calc(100vw-2rem))] -translate-x-1/2 overflow-hidden rounded-[24px] focus:outline-none">
          <D.Title className="sr-only">Command palette</D.Title>
          <D.Description className="sr-only">Search pages, topics, postings and example initiatives.</D.Description>
          <Command shouldFilter={false} loop label="Command palette">
            <div className="flex items-center gap-2 border-b border-border px-3.5">
              <Command.Input
                value={q}
                onValueChange={setQ}
                autoFocus
                placeholder="Search skills, tasks, postings, initiatives…"
                className="h-12 flex-1 bg-transparent text-sm text-fg outline-none placeholder:text-faint"
              />
              {idx.isFetching && <Loader2 className="size-4 animate-spin text-faint" />}
              <Kbd>esc</Kbd>
            </div>
            <Command.List className="max-h-[min(420px,60vh)] overflow-y-auto p-1.5 [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:pt-2 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:font-medium [&_[cmdk-group-heading]]:text-faint">
              {q.trim() === "" ? (
                <>
                  <Command.Group heading="Navigate">
                    {NAV_ITEMS.map((n) => (
                      <Item key={n.href} onSelect={() => go(n.href)} icon={<n.icon className="size-4 text-muted" />} title={n.label} subtitle={n.description} />
                    ))}
                  </Command.Group>
                  <Command.Group heading="Actions">
                    <Item
                      onSelect={() => {
                        setTheme(resolvedTheme === "dark" ? "light" : "dark");
                        onOpenChange(false);
                      }}
                      icon={resolvedTheme === "dark" ? <Sun className="size-4 text-muted" /> : <Moon className="size-4 text-muted" />}
                      title={`Switch to ${resolvedTheme === "dark" ? "light" : "dark"} theme`}
                    />
                    <Item onSelect={() => go("/present")} icon={<Presentation className="size-4 text-muted" />} title="Start presentation" subtitle="5- or 10-minute guided sequence" />
                  </Command.Group>
                </>
              ) : (
                <>
                  <Command.Empty className="px-3 py-8 text-center text-sm text-muted">
                    {idx.isLoading ? "Loading index…" : `No matches for “${q}”. Search is lexical (names and descriptions), not semantic.`}
                  </Command.Empty>
                  {grouped.map(([type, items]) => {
                    const M = TYPE_META[type];
                    return (
                      <Command.Group key={type} heading={M.label}>
                        {items.map((it) => (
                          <Item key={it.id} value={it.id} onSelect={() => go(it.href)} icon={<M.icon className="size-4" style={{ color: M.color }} />} title={it.title} subtitle={it.subtitle} />
                        ))}
                      </Command.Group>
                    );
                  })}
                </>
              )}
            </Command.List>
            <div className="flex items-center gap-3 border-t border-border px-3.5 py-2 text-2xs text-faint">
              <span className="inline-flex items-center gap-1"><Kbd>↑</Kbd><Kbd>↓</Kbd> navigate</span>
              <span className="inline-flex items-center gap-1"><Kbd><CornerDownLeft className="size-2.5" /></Kbd> open</span>
              <span className="ml-auto">Lexical search over the local snapshot</span>
            </div>
          </Command>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}

function Item({ icon, title, subtitle, onSelect, value }: { icon: React.ReactNode; title: string; subtitle?: string; onSelect: () => void; value?: string }) {
  return (
    <Command.Item
      value={value ?? title}
      onSelect={onSelect}
      className="flex cursor-pointer items-center gap-3 rounded-xl px-2.5 py-2 text-[13px] text-fg-2 data-[selected=true]:bg-surface-3 data-[selected=true]:text-fg"
    >
      <span className="shrink-0">{icon}</span>
      <span className="min-w-0 flex-1">
        <span className="block truncate">{title}</span>
        {subtitle ? <span className="block truncate text-xs text-faint">{subtitle}</span> : null}
      </span>
    </Command.Item>
  );
}
