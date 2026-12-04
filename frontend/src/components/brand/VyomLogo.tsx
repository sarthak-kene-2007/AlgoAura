import React, { useId } from "react";
import { cn } from "@/lib/utils";

interface VyomLogoProps {
  variant?: "on-dark" | "on-light";
  size?: "sm" | "md" | "lg";
  showTagline?: boolean;
  className?: string;
}

/**
 * Official VYOM AI Brand Logo
 * Stylized V-shaped symbol combining electric blue (#168BEA), royal/violet purple
 * (#5527C8 / #813DE0), and vibrant orange (#FF781F) gradients with a 4-point spark star.
 */
export function VyomLogo({
  variant = "on-dark",
  size = "md",
  showTagline = false,
  className,
}: VyomLogoProps) {
  const uid = useId().replace(/:/g, "");
  const leftGradId = `vyom-left-${uid}`;
  const rightGradId = `vyom-right-${uid}`;
  const sparkGradId = `vyom-spark-${uid}`;

  const dims =
    size === "sm"
      ? { icon: 32, title: "text-base", tag: "text-[10px]" }
      : size === "lg"
      ? { icon: 46, title: "text-2xl", tag: "text-xs" }
      : { icon: 38, title: "text-xl", tag: "text-[11px]" };

  return (
    <div className={cn("inline-flex items-center gap-3 select-none", className)}>
      <div
        className={cn(
          "relative flex shrink-0 items-center justify-center rounded-2xl p-1.5",
          variant === "on-dark"
            ? "bg-white/10 ring-1 ring-white/15 shadow-inner"
            : "bg-gradient-to-br from-[#F3EEFF] via-[#FFF3E8] to-[#FFFFFF] ring-1 ring-[#E7DCFF] shadow-sm"
        )}
      >
        <svg
          width={dims.icon}
          height={dims.icon}
          viewBox="0 0 64 64"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          aria-label="Vyom AI logo mark"
        >
          <defs>
            <linearGradient
              id={leftGradId}
              x1="10"
              y1="12"
              x2="36"
              y2="54"
              gradientUnits="userSpaceOnUse"
            >
              <stop offset="0%" stopColor="#168BEA" />
              <stop offset="55%" stopColor="#5527C8" />
              <stop offset="100%" stopColor="#813DE0" />
            </linearGradient>
            <linearGradient
              id={rightGradId}
              x1="54"
              y1="14"
              x2="28"
              y2="54"
              gradientUnits="userSpaceOnUse"
            >
              <stop offset="0%" stopColor="#FF781F" />
              <stop offset="55%" stopColor="#813DE0" />
              <stop offset="100%" stopColor="#5527C8" />
            </linearGradient>
            <linearGradient
              id={sparkGradId}
              x1="40"
              y1="6"
              x2="56"
              y2="22"
              gradientUnits="userSpaceOnUse"
            >
              <stop offset="0%" stopColor="#FFD5B5" />
              <stop offset="50%" stopColor="#FF781F" />
              <stop offset="100%" stopColor="#168BEA" />
            </linearGradient>
          </defs>

          {/* Left dynamic wing of the V */}
          <path
            d="M11 15.5C11 13.5 12.6 12 14.6 12H21.2C22.9 12 24.4 13 25 14.6L34.2 39.2L29.6 50.5C28.7 52.6 25.8 52.7 24.8 50.6L11.4 18.2C11.1 17.3 11 16.4 11 15.5Z"
            fill={`url(#${leftGradId})`}
          />

          {/* Right sweeping orange-to-violet ribbon of the V */}
          <path
            d="M52.8 18.4L34.8 52.1C33.4 54.6 29.9 54.5 28.6 52L25.4 45.6L39.6 15.2C40.4 13.5 42.1 12.4 44 12.4H49.6C52.3 12.4 54.1 15.8 52.8 18.4Z"
            fill={`url(#${rightGradId})`}
          />

          {/* Subtle luminous inner fold */}
          <path
            d="M27.4 47.4L34.2 39.2L31.4 50.6C30.4 52.7 28.3 52.6 27.4 47.4Z"
            fill="#168BEA"
            fillOpacity="0.45"
          />

          {/* Official 4-point star/spark element */}
          <path
            d="M47 4.5L48.9 9.6L54 11.5L48.9 13.4L47 18.5L45.1 13.4L40 11.5L45.1 9.6L47 4.5Z"
            fill={`url(#${sparkGradId})`}
          />
          <circle cx="54.5" cy="6.5" r="1.7" fill="#FF781F" />
        </svg>
      </div>

      <div className="flex flex-col leading-none">
        <div className="flex items-baseline gap-1.5">
          <span
            className={cn(
              "font-extrabold tracking-tight",
              dims.title,
              variant === "on-dark" ? "text-white" : "text-[#10152F]"
            )}
          >
            VYOM
          </span>
          <span
            className={cn(
              "font-extrabold tracking-tight bg-gradient-to-r from-[#FF781F] via-[#813DE0] to-[#168BEA] bg-clip-text text-transparent",
              dims.title
            )}
          >
            AI
          </span>
        </div>
        {showTagline && (
          <span
            className={cn(
              "mt-1 font-medium tracking-wide",
              dims.tag,
              variant === "on-dark" ? "text-[#FFD5B5]/90" : "text-[#5527C8]/80"
            )}
          >
            Think. Create. Achieve.
          </span>
        )}
      </div>
    </div>
  );
}
