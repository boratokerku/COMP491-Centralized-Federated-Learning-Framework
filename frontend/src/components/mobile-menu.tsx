"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { REPO_URL, nav } from "@/content/site";
import { GitHubIcon } from "./ui";

const focus = "focus-visible:outline-2! focus-visible:outline-offset-2! focus-visible:outline-[#8B7CFF]!";

/** The menu below the lg breakpoint: a round button that drops a glass panel under the header. */
export function MobileMenu() {
  const pathname = usePathname();
  // Remembering the page the menu was opened on closes it by itself after a navigation.
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === pathname;
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpenOn(null);
      button.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="lg:hidden">
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls="mobile-menu"
        aria-label={open ? "Close menu" : "Open menu"}
        onClick={() => setOpenOn(open ? null : pathname)}
        className={`menu-button grid h-11 w-11 place-items-center rounded-full border border-white/[0.12] hover:bg-white/[0.06] focus-visible:rounded-full! ${focus}`}
      >
        <span aria-hidden className="menu-icon" data-open={open || undefined}>
          <span />
          <span />
          <span />
        </span>
      </button>

      <div id="mobile-menu" className="mobile-menu absolute inset-x-0 top-full" data-open={open || undefined}>
        <div className="wrap overflow-hidden">
          {/* Opaque: a blur does not work inside the header's own blur, and page text showed through. */}
          <div className="mt-2 rounded-3xl border border-white/[0.08] bg-[#0B0B16] p-3 shadow-[0_24px_48px_-12px_rgb(0_0_0/0.8)]">
            <ul className="flex flex-col gap-1">
              {nav.map((item, i) => {
                const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
                return (
                  <li key={item.href} className="mobile-menu-item" style={{ "--n": i } as CSSProperties}>
                    <Link
                      href={item.href}
                      aria-current={active ? "page" : undefined}
                      // A link to another page closes the menu through the page change; the link
                      // to this page goes nowhere, so it closes the menu itself.
                      onClick={active ? () => setOpenOn(null) : undefined}
                      className={`flex min-h-12 w-full items-center rounded-full px-5 font-[family-name:var(--font-space-grotesk)] text-[17px] font-medium transition-colors focus-visible:rounded-full! ${focus} ${
                        active ? "bg-[#8B7CFF] text-[#0B0820]" : "text-[#A9A9BE] hover:bg-white/[0.06] hover:text-white"
                      }`}
                    >
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
            <div
              className="mobile-menu-item mt-3 flex flex-col gap-2 font-[family-name:var(--font-inter)] text-sm font-medium"
              style={{ "--n": nav.length } as CSSProperties}
            >
              <a
                href={REPO_URL}
                target="_blank"
                rel="noopener noreferrer"
                className={`inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-full border border-white/[0.12] text-[#F2F2F7] hover:bg-white/[0.06] focus-visible:rounded-full! ${focus}`}
              >
                <GitHubIcon className="h-[18px] w-[18px]" />
                GitHub
              </a>
              <Link
                href="/login"
                prefetch={false}
                className={`inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-[#F2F2F7] text-[#0B0820] hover:bg-white focus-visible:rounded-full! ${focus}`}
              >
                <svg viewBox="0 0 16 16" aria-hidden className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth={1.6}>
                  <rect x="3" y="7" width="10" height="7" rx="1.5" />
                  <path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2" />
                </svg>
                Admin login
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
