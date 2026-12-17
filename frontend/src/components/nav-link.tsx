"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { CSSProperties, ReactNode } from "react";

/** A menu link that shows when it is the current page. `exact` for "/" and "/app". */
export function NavLink({
  href,
  exact,
  variant = "top",
  hover,
  children,
}: {
  href: string;
  exact?: boolean;
  variant?: "top" | "tab" | "pill";
  /** Colour on hover, for the top menu. */
  hover?: string;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const active = exact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
  if (variant === "pill") {
    return (
      <Link
        href={href}
        aria-current={active ? "page" : undefined}
        className={`inline-flex min-h-11 items-center rounded-full px-5 py-3 font-[family-name:var(--font-space-grotesk)] text-[17px] font-medium leading-none transition-colors duration-150 focus-visible:rounded-full! focus-visible:outline-2! focus-visible:outline-offset-2! focus-visible:outline-[#8B7CFF]! ${
          active ? "bg-[#8B7CFF] text-[#0B0820]" : "text-[#A9A9BE] hover:bg-white/[0.06] hover:text-white"
        }`}
      >
        {children}
      </Link>
    );
  }
  const base =
    variant === "tab"
      ? "whitespace-nowrap border-b-2 px-3 py-3 text-sm transition-colors"
      : "rounded-md px-2.5 py-1.5 text-sm transition-colors";
  const state =
    variant === "tab"
      ? active
        ? "border-accent font-medium text-foreground"
        : "border-transparent text-muted hover:text-foreground"
      : active
        ? "bg-accent-soft font-medium text-accent"
        : "text-muted hover:bg-surface hover:text-foreground";
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`${base} ${state} ${hover ? "nav-hover" : ""}`}
      style={hover ? ({ "--hover": hover } as CSSProperties) : undefined}
    >
      {children}
    </Link>
  );
}
