import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
export type ButtonSize = "md" | "sm";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-turmeric text-ink border-[1.5px] border-ink font-semibold hover:bg-[#e3a314] active:translate-y-px",
  secondary:
    "bg-bg-raised text-fg border-[1.5px] border-border-strong font-medium hover:bg-bg-sunk",
  danger:
    "bg-chili text-paper border-[1.5px] border-ink font-semibold hover:bg-[#b03019]",
  ghost:
    "bg-transparent text-fg border border-transparent font-medium hover:bg-bg-sunk hover:border-border",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  md: "min-h-11 px-4 py-2 text-sm",
  sm: "min-h-11 px-3 py-1.5 text-sm",
};

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  disabled,
  type = "button",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-[6px] transition-colors duration-150 ease-out disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
