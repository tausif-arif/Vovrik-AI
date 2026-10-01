/**
 * Buttons and cards from the DESIGN.md component set.
 *
 * Two scales exist by design and DESIGN.md is explicit that they must not be mixed on
 * one screen: `pill` (100px radius, marketing scale) and `sm` (6px radius, in-app nav
 * scale). `variant="pill"` is for a page's primary conversion action; everything
 * inside the app shell uses `size="sm"`.
 */
import type { ButtonHTMLAttributes, ReactNode } from "react";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "pill";
  loading?: boolean;
  children: ReactNode;
};

const variants = {
  primary: "bg-ink text-white hover:bg-[#383838] border border-transparent",
  secondary: "bg-canvas text-ink border border-hairline hover:bg-canvas-soft-2",
  ghost: "bg-transparent text-body hover:bg-canvas-soft-2 border border-transparent",
  danger: "bg-error text-white border border-transparent hover:bg-error-deep",
} as const;

const sizes = {
  // In-app scale: 32px tall, 6px radius.
  sm: "h-8 px-3 text-sm rounded-sm",
  md: "h-10 px-4 text-sm rounded-sm",
  // Marketing scale: ~48px tall, 100px radius.
  pill: "h-12 px-6 text-base rounded-pill",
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
      // Disabled while loading as well as on `disabled`, otherwise a double-click
      // during a signup creates two tenants.
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={`inline-flex items-center justify-center gap-2 font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${variants[variant]} ${sizes[size]} ${className}`}
      {...rest}
    >
      {loading ? (
        <span
          aria-hidden
          className="size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      ) : null}
      {children}
    </button>
  );
}

/** Card surface. `soft` matches `card-soft`, `plain` matches `card-marketing`. */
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
      className={`rounded-lg p-6 shadow-level-2 ${soft ? "bg-canvas-soft" : "bg-canvas"} ${className}`}
    >
      {children}
    </div>
  );
}

/**
 * Mono uppercase eyebrow. The brand uses mono only for technical labels, so this is
 * deliberately not used for body copy.
 */
export function Eyebrow({ children }: { children: ReactNode }) {
  return (
    <span className="label-mono uppercase tracking-wide text-mute">{children}</span>
  );
}
