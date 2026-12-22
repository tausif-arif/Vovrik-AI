/**
 * Premium Form TextField Primitive for Vovrik AI Agent Platform.
 * - Floating borderless input surface with stacked shadow.
 * - SaaS Orange focus ring indicator.
 * - Stark Ink (#0f172a) text, slate body label, muted helper.
 * - Mobile-first touch-friendly height.
 */
import type { InputHTMLAttributes, ReactNode } from "react";

const fieldBase =
  "w-full rounded-md bg-canvas px-3.5 text-ink border border-hairline " +
  "placeholder:text-mute transition-colors " +
  "focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary " +
  "disabled:cursor-not-allowed disabled:bg-canvas-soft-2 disabled:text-mute " +
  "aria-[invalid=true]:border-error aria-[invalid=true]:ring-1 aria-[invalid=true]:ring-error";

type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  error?: string;
  hint?: string;
  large?: boolean;
  children?: ReactNode;
};

export function TextField({
  label,
  error,
  hint,
  large = false,
  id,
  className = "",
  ...input
}: TextFieldProps) {
  const fieldId = id ?? `field-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={fieldId} className="text-xs font-medium text-ink">
        {label}
      </label>
      <input
        id={fieldId}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? `${fieldId}-help` : undefined}
        className={`${fieldBase} ${large ? "h-12 text-base" : "h-10 text-sm"} ${className}`}
        {...input}
      />
      {error ? (
        <p id={`${fieldId}-help`} role="alert" className="text-xs font-medium text-error">
          {error}
        </p>
      ) : hint ? (
        <p id={`${fieldId}-help`} className="text-xs text-mute">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
