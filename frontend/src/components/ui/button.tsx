import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { forwardRef, type ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export const buttonVariants = cva(
  "inline-flex select-none items-center justify-center gap-1.5 whitespace-nowrap rounded-full text-[13px] font-medium transition-[background,color,border,box-shadow,transform] duration-200 active:scale-[0.98] disabled:pointer-events-none disabled:opacity-45 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        primary:
          "bg-[linear-gradient(180deg,color-mix(in_oklab,var(--accent)_92%,white),var(--accent))] text-accent-fg shadow-[0_8px_24px_-10px_color-mix(in_oklab,var(--accent)_80%,transparent),inset_0_1px_0_rgb(255_255_255/0.25)] hover:brightness-[1.06]",
        secondary: "glass text-fg-2 hover:border-border-strong hover:text-fg",
        ghost: "text-muted hover:bg-surface-3 hover:text-fg",
        outline: "border border-border-strong text-fg-2 hover:bg-surface-3 hover:text-fg",
        subtle: "bg-surface-3 text-fg-2 hover:text-fg",
      },
      size: { sm: "h-8 px-3.5 text-xs [&_svg]:size-3.5", md: "h-9 px-4", lg: "h-11 px-6 text-[15px]", icon: "size-9", "icon-sm": "size-8 [&_svg]:size-3.5" },
    },
    defaultVariants: { variant: "secondary", size: "md" },
  },
);

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, asChild, ...p }, ref) => {
  const C = asChild ? Slot : "button";
  return <C ref={ref} className={cn(buttonVariants({ variant, size }), className)} {...p} />;
});
Button.displayName = "Button";
