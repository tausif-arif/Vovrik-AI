/**
 * Form primitives.
 *
 * Built from the DESIGN.md `form-input` / `form-input-lg` tokens rather than shipping
 * a component library, because the brand specifies exact heights, radii and focus
 * treatment. All visual values come from theme tokens (RULES.frontend 25).
 */
import type { InputHTMLAttributes, ReactNode } from "react";

const fieldBase =
  "w-full rounded-sm border border-hairline bg-canvas px-3 text-ink " +
  "placeholder:text-mute transition-colors " +
  "focus:outline-none focus:border-link focus:ring-1 focus:ring-link " +
  "disabled:cursor-not-allowed disabled:bg-canvas-soft-2 disabled:text-mute " +
  "aria-[invalid=true]:border-error aria-[invalid=true]:ring-error";

type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  /** Shown under the field, in error red. */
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
  // The id has to exist for the label to be associated with the input; without it a
  // screen reader announces the field as unlabelled.
  const fieldId = id ?? `field-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;

  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={fieldId} className="text-sm font-medium text-body">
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
        <p id={`${fieldId}-help`} role="alert" className="text-sm text-error">
          {error}
        </p>
      ) : hint ? (
        <p id={`${fieldId}-help`} className="text-sm text-mute">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
