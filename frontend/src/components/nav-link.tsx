"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

/** A menu pill that shows when it is the current page: always violet. `exact` for "/" and "/app". */
export function NavLink({
  href,
  exact,
  variant = "pill",
  children,
}: {
  href: string;
  exact?: boolean;
  /** "pill" is the public menu; "tab" is the same look, a step smaller, for the internal area. */
  variant?: "tab" | "pill";
  children: ReactNode;
}) {
  const pathname = usePathname();
  const active = exact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
  const size =
    variant === "pill"
      ? "px-5 py-3 text-[17px]"
      : "whitespace-nowrap px-4 py-2.5 text-[15px]";
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`inline-flex min-h-11 items-center rounded-full font-display font-medium leading-none transition-colors duration-150 ${size} ${
        active ? "bg-accent text-on-accent" : "text-text-3 hover:bg-white/[0.06] hover:text-text"
      }`}
    >
      {children}
    </Link>
  );
}
