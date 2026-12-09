"use client";
import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export const Dialog = D.Root;
export const DialogTrigger = D.Trigger;
export const DialogClose = D.Close;

export function DialogContent({ children, className, title, description, hideTitle }: { children: ReactNode; className?: string; title: string; description?: string; hideTitle?: boolean }) {
  return (
    <D.Portal>
      <D.Overlay className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm" />
      <D.Content className={cn("fixed top-[12vh] left-1/2 z-50 w-[min(640px,calc(100vw-2rem))] -translate-x-1/2 glass-raised rounded-[22px] focus:outline-none", className)}>
        <D.Title className={cn("text-sm font-semibold", hideTitle && "sr-only")}>{title}</D.Title>
        {description ? <D.Description className="sr-only">{description}</D.Description> : <D.Description className="sr-only">{title}</D.Description>}
        {children}
      </D.Content>
    </D.Portal>
  );
}

/** Contextual drawer: a floating glass panel that slides in from the right. */
export function Sheet({ open, onOpenChange, title, children, width = 460 }: { open: boolean; onOpenChange: (v: boolean) => void; title: string; children: ReactNode; width?: number }) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="sheet-overlay fixed inset-0 z-50 bg-black/25 backdrop-blur-[2px]" />
        <D.Content
          className="sheet-panel glass-raised fixed inset-y-2 right-2 z-50 flex max-w-[calc(100vw-1rem)] flex-col overflow-hidden rounded-[24px] focus:outline-none sm:inset-y-3 sm:right-3"
          style={{ width }}
        >
          <div className="flex h-14 shrink-0 items-center justify-between px-5">
            <D.Title className="text-[15px] font-semibold tracking-tight">{title}</D.Title>
            <D.Description className="sr-only">{title}</D.Description>
            <D.Close className="flex size-8 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface-3 hover:text-fg" aria-label="Close">
              <X className="size-4" />
            </D.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
