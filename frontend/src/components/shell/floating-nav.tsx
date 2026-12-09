"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { motion, useReducedMotion } from "motion/react";
import { Maximize, Menu, Minimize, Moon, Search, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import { NAV, isActive } from "./nav";
import { LogoMark } from "./logo";
import { StatusMenu } from "./status-menu";
import { Tip } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

function IconButton({ label, onClick, children, pressed }: { label: string; onClick: () => void; children: React.ReactNode; pressed?: boolean }) {
  return (
    <Tip content={label} side="bottom">
      <button
        type="button"
        onClick={onClick}
        aria-label={label}
        aria-pressed={pressed}
        className="flex size-9 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface-3 hover:text-fg [&_svg]:size-4"
      >
        {children}
      </button>
    </Tip>
  );
}

export function useFullscreen() {
  const [on, setOn] = useState(false);
  useEffect(() => {
    const f = () => setOn(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange", f);
    return () => document.removeEventListener("fullscreenchange", f);
  }, []);
  const toggle = () => {
    if (document.fullscreenElement) void document.exitFullscreen?.().catch(() => {});
    else void document.documentElement.requestFullscreen?.().catch(() => {});
  };
  return { on, toggle };
}

/** Compact floating glass navigation: five destinations, search, data status, theme and full screen. */
export function FloatingNav({ onSearch, onMenu, snapshotVersion, generatedAt }: { onSearch: () => void; onMenu: () => void; snapshotVersion: string; generatedAt: string }) {
  const pathname = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const reduce = useReducedMotion();
  const fs = useFullscreen();
  const [mounted, setMounted] = useState(false);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- hydration guard for the theme icon
  useEffect(() => setMounted(true), []);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const f = () => setScrolled(window.scrollY > 8);
    f();
    window.addEventListener("scroll", f, { passive: true });
    return () => window.removeEventListener("scroll", f);
  }, []);

  return (
    <header className="pointer-events-none fixed inset-x-0 top-0 z-40 flex justify-center px-3 pt-3 sm:pt-4">
      <div
        className={cn(
          "glass-strong pointer-events-auto flex h-14 w-full max-w-[1180px] items-center gap-1 rounded-full pr-2 pl-3 transition-shadow duration-300",
          scrolled && "shadow-[var(--shadow-lg)]",
        )}
      >
        <button type="button" onClick={onMenu} aria-label="Open navigation" className="flex size-9 items-center justify-center rounded-full text-muted hover:bg-surface-3 hover:text-fg md:hidden">
          <Menu className="size-4.5" />
        </button>
        <Link href="/" className="flex shrink-0 items-center gap-2.5 rounded-full py-1 pr-3 pl-1" aria-label="Workforce Taxonomy Engine — home">
          <LogoMark />
          <span className="hidden text-[14px] font-semibold tracking-[-0.01em] text-fg xl:inline">Workforce Taxonomy Engine</span>
        </Link>

        <nav aria-label="Primary" className="mx-auto hidden md:block">
          <ul className="flex items-center gap-0.5">
            {NAV.map((it) => {
              const active = isActive(it, pathname);
              return (
                <li key={it.href} className="relative">
                  {active && (
                    <motion.span
                      layoutId="nav-active"
                      transition={reduce ? { duration: 0 } : { type: "spring", stiffness: 420, damping: 36 }}
                      className="absolute inset-0 rounded-full bg-surface-3 shadow-[inset_0_1px_0_var(--glass-edge)]"
                    />
                  )}
                  <Link
                    href={it.href}
                    aria-current={active ? "page" : undefined}
                    className={cn("relative flex h-9 items-center rounded-full px-3.5 text-[13.5px] font-medium transition-colors lg:px-4", active ? "text-fg" : "text-muted hover:text-fg")}
                  >
                    <span className="lg:hidden">{it.short ?? it.label}</span>
                    <span className="hidden lg:inline">{it.label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="ml-auto flex items-center gap-0.5 md:ml-0">
          <IconButton label="Search (⌘K)" onClick={onSearch}>
            <Search />
          </IconButton>
          <StatusMenu snapshotVersion={snapshotVersion} generatedAt={generatedAt} />
          <IconButton label="Toggle theme" onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}>
            {mounted && resolvedTheme === "light" ? <Moon /> : <Sun />}
          </IconButton>
          <IconButton label={fs.on ? "Exit full screen" : "Full screen"} onClick={fs.toggle} pressed={fs.on}>
            {fs.on ? <Minimize /> : <Maximize />}
          </IconButton>
        </div>
      </div>
    </header>
  );
}
