import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl text-sm font-semibold transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#813DE0]/50 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 cursor-pointer active:scale-[0.99]",
  {
    variants: {
      variant: {
        default:
          "bg-[#5527C8] text-white shadow-sm hover:bg-[#471FB0] hover:shadow-md",
        vyom:
          "vyom-cta-gradient text-white shadow-md shadow-[#5527C8]/20 hover:shadow-lg hover:shadow-[#FF781F]/25",
        orange:
          "bg-[#FF781F] text-white shadow-sm hover:bg-[#E86612] hover:shadow-md",
        outline:
          "border border-[#E7DCFF] bg-white text-[#10152F] hover:bg-[#F3EEFF] hover:border-[#813DE0]/40",
        soft:
          "bg-[#F3EEFF] text-[#5527C8] hover:bg-[#E7DCFF]",
        softOrange:
          "bg-[#FFF3E8] text-[#C8530A] border border-[#FFD5B5] hover:bg-[#FFE3CC]",
        ghost:
          "text-[#10152F]/75 hover:bg-[#F3EEFF]/80 hover:text-[#5527C8]",
        destructive:
          "bg-[#EF5350] text-white hover:bg-[#DC423F]",
      },
      size: {
        default: "h-10 px-4 py-2",
        sm: "h-8.5 rounded-lg px-3 text-xs",
        lg: "h-11 rounded-2xl px-6 text-sm",
        icon: "h-9 w-9 rounded-xl",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";

export { Button, buttonVariants };
