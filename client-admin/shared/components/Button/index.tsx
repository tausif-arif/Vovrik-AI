/**
 * Button and Card components for Vovrik AI Agent Platform.
 * Follows DESIGN.md and RULES.frontend.md:
 * - Pure SaaS light mode (no dark mode, no gradients, no harsh borders).
 * - Primary action uses SaaS Orange (#f97316).
 * - Text color is stark ink (#0f172a) or white on primary, never orange.
 * - Mobile-first touch-friendly sizing with stacked elevation.
 */
import type { ButtonHTMLAttributes, ReactNode } from "react";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg" | "pill";
  loading?: boolean;
  children: ReactNode;
};

const variants = {
  primary:
    "bg-primary text-on-primary hover:bg-primary-hover active:bg-primary-active shadow-level-2 hover:shadow-level-3 active:scale-[0.99] transition-all",
  secondary:
    "bg-canvas text-ink shadow-level-1 hover:bg-canvas-soft hover:shadow-level-2 active:scale-[0.99] transition-all",
  ghost:
    "bg-transparent text-body hover:text-ink hover:bg-canvas-soft-2 transition-colors",
  danger:
    "bg-error text-white hover:bg-error-deep shadow-level-2 hover:shadow-level-3 transition-all",
} as const;

const sizes = {
  sm: "h-9 px-3 text-xs rounded-sm",
  md: "h-10 px-4 text-sm rounded-sm",
  lg: "h-11 px-5 text-sm rounded-md",
  pill: "h-12 px-6 text-sm font-semibold rounded-pill",
} as const;

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  disabled,
  className = "",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={`inline-flex items-center justify-center gap-2 font-medium select-none cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${sizes[size]} ${className}`}
      {...rest}
    >
      {loading ? (
        <span
          aria-hidden
          className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      ) : null}
      {children}
    </button>
  );
}

/**
 * Floating Borderless Card Surface.
 * Uses soft stacked natural shadows instead of borders.
 */
export function Card({
  children,
  className = "",
  soft = false,
}: {
  children: ReactNode;
  className?: string;
  soft?: boolean;
}) {
  return (
    <div
      className={`rounded-lg p-5 md:p-6 shadow-level-2 transition-shadow ${soft ? "bg-canvas-soft" : "bg-canvas"} ${className}`}
    >
      {children}
    </div>
  );
}

/**
 * Technical Eyebrow label in Inter font.
 */
export function Eyebrow({ children }: { children: ReactNode }) {
  return (
    <span className="label-mono uppercase tracking-wider text-mute font-semibold">
      {children}
    </span>
  );
}
