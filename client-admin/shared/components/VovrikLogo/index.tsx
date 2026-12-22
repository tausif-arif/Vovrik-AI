"use client";

interface VovrikLogoProps {
  size?: number;
  className?: string;
}

export function VovrikLogo({ size = 28, className = "" }: VovrikLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 128 128"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      <path
        d="M14 22H49L64 52L58 64L42 34H33L60.5 89H67.5L74 102H54L14 22Z"
        fill="#171717"
      />
      <path
        d="M79 22H114L74 102L67.5 89L95 34H86L64.5 77L58 64L79 22Z"
        fill="#f97316"
      />
    </svg>
  );
}
