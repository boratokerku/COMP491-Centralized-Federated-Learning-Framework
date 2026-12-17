"use client";

import { useEffect, useRef, type ReactNode } from "react";

/** Wraps the home page sections. Each `[data-reveal-section]` fades its `.reveal` items in the first
 * time it comes into view. Without scripts, or with reduced motion, everything is simply visible. */
export function RevealOnScroll({ children }: { children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = root.current;
    if (!container) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const sections = [...container.querySelectorAll<HTMLElement>("[data-reveal-section]")];
    // Whatever is already on screen when the page opens is shown at once, not animated.
    const fold = window.innerHeight;
    sections.forEach((el) => {
      if (el.getBoundingClientRect().top < fold * 0.6) el.setAttribute("data-seen", "");
    });
    container.classList.add("reveal-anim");
    const observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          e.target.setAttribute("data-seen", "");
          observer.unobserve(e.target);
        }
      },
      { threshold: 0.2 },
    );
    sections.filter((el) => !el.hasAttribute("data-seen")).forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  return <div ref={root}>{children}</div>;
}
