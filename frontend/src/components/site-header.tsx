import Link from "next/link";
import { REPO_URL, nav } from "@/content/site";
import { MobileMenu } from "./mobile-menu";
import { NavLink } from "./nav-link";
import { GitHubIcon, Logo } from "./ui";

const focus = "focus-visible:outline-2! focus-visible:outline-offset-2! focus-visible:outline-[#8B7CFF]!";

/** The floating pill menu of the public pages. Fonts come from the public layout. */
export function SiteHeader() {
  return (
    <header className="sticky top-0 z-50 bg-[rgba(6,6,12,0.7)] py-4 backdrop-blur-[12px]">
      <div className="wrap">
      <nav
        aria-label="Main"
        className="flex items-center justify-between gap-4 rounded-full border border-white/[0.08] bg-white/[0.03] py-2 pr-2 pl-5"
      >
        <Link
          href="/"
          className={`flex items-center gap-2.5 rounded-full font-[family-name:var(--font-space-grotesk)] text-lg font-bold text-white focus-visible:rounded-full! ${focus}`}
        >
          <span className="[&>svg]:h-6 [&>svg]:w-6">
            <Logo />
          </span>
          FedUp
        </Link>

        <ul className="hidden items-center gap-1.5 lg:flex">
          {nav.map((item) => (
            <li key={item.href}>
              <NavLink href={item.href} exact={item.href === "/"} variant="pill">
                {item.label}
              </NavLink>
            </li>
          ))}
        </ul>

        <div className="hidden items-center gap-2 font-[family-name:var(--font-inter)] text-sm font-medium lg:flex">
          <a
            href={REPO_URL}
            aria-label="GitHub repository"
            target="_blank"
            rel="noopener noreferrer"
            className={`grid h-11 w-11 place-items-center rounded-full border border-white/[0.12] text-[#F2F2F7] transition-colors hover:bg-white/[0.06] focus-visible:rounded-full! ${focus}`}
          >
            <GitHubIcon className="h-[18px] w-[18px]" />
          </a>
          {/* A signed-in visitor is sent on to /app by the login page. */}
          <Link
            href="/login"
            prefetch={false}
            className={`inline-flex min-h-11 items-center gap-2 rounded-full bg-[#F2F2F7] px-[18px] py-2.5 text-[#0B0820] transition-colors hover:bg-white focus-visible:rounded-full! ${focus}`}
          >
            <svg viewBox="0 0 16 16" aria-hidden className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth={1.6}>
              <rect x="3" y="7" width="10" height="7" rx="1.5" />
              <path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2" />
            </svg>
            Admin login
          </Link>
        </div>

        <MobileMenu />
      </nav>
      </div>
    </header>
  );
}
