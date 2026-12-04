import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors",
  {
    variants: {
      variant: {
        default: "border-[#E7DCFF] bg-[#F3EEFF] text-[#5527C8]",
        purple: "border-[#E7DCFF] bg-[#F3EEFF] text-[#5527C8]",
        blue: "border-[#168BEA]/25 bg-[#168BEA]/10 text-[#1068B5]",
        orange: "border-[#FFD5B5] bg-[#FFF3E8] text-[#C8530A]",
        missing: "border-[#FF781F]/35 bg-[#FFE3CC] text-[#B84509]",
        contradiction: "border-[#EF5350]/35 bg-[#FEECEC] text-[#C62828]",
        verified: "border-[#36B978]/35 bg-[#E7FAF1] text-[#1C7C4E]",
        gap: "border-[#EF5350]/40 bg-[#FEECEC] text-[#C62828]",
        developing: "border-[#FFB74D]/50 bg-[#FFF5E2] text-[#A86200]",
        mastered: "border-[#36B978]/40 bg-[#E7FAF1] text-[#1C7C4E]",
        navy: "border-[#10152F]/15 bg-[#10152F] text-white",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}
