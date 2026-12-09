"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { CommandPalette } from "./command-palette";
import { FloatingNav } from "./floating-nav";
import { Logo } from "./logo";
import { NAV, SECONDARY, isActive } from "./nav";
import { Sheet } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

export function AppShell({ children, snapshotVersion, generatedAt }: { children: ReactNode; snapshotVersion: string; generatedAt: string }) {
  const [palette, setPalette] = useState(false);
  const [mobile, setMobile] = useState(false);
  const pathname = usePathname();

  // eslint-disable-next-line react-hooks/set-state-in-effect -- close the mobile drawer on navigation
  useEffect(() => setMobile(false), [pathname]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      const typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable);
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette((v) => !v);
      } else if (!typing && e.key === "/" && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        setPalette(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="min-h-dvh">
      <a href="#main" className="sr-only z-[70] rounded-full bg-accent px-4 py-2 text-accent-fg focus:not-sr-only focus:fixed focus:top-3 focus:left-3">
        Skip to content
      </a>
      <FloatingNav onSearch={() => setPalette(true)} onMenu={() => setMobile(true)} snapshotVersion={snapshotVersion} generatedAt={generatedAt} />
      <main id="main" className="min-w-0">
        {children}
      </main>
      <CommandPalette open={palette} onOpenChange={setPalette} />
      <Sheet open={mobile} onOpenChange={setMobile} title="Navigation" width={300}>
        <div className="px-3 pb-4">
          <div className="mb-4 px-2"><Logo /></div>
          {[NAV, SECONDARY].map((items, k) => (
            <ul key={k} className={cn("space-y-0.5", k > 0 && "mt-4 border-t border-border pt-4")}>
              {items.map((it) => (
                <li key={it.href}>
                  <Link href={it.href} className={cn("flex h-11 items-center gap-3 rounded-2xl px-3 text-[15px]", isActive(it, pathname) ? "bg-surface-3 text-fg" : "text-muted")}>
                    <it.icon className="size-4.5" /> {it.label}
                  </Link>
                </li>
              ))}
            </ul>
          ))}
        </div>
      </Sheet>
    </div>
  );
}
