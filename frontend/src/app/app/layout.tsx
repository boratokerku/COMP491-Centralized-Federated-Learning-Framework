import Link from "next/link";
import { logout } from "@/app/login/actions";
import { NavLink } from "@/components/nav-link";
import { buttonClass, Chip, Logo } from "@/components/ui";
import { currentUser } from "@/lib/auth/guard";

const tabs = [
  { href: "/app", label: "Overview", exact: true },
  { href: "/app/rounds", label: "Live round" },
  { href: "/app/runs", label: "Runs" },
  { href: "/app/dashboards", label: "Dashboards" },
  { href: "/app/updates", label: "Update inbox" },
  { href: "/app/logs", label: "Event log" },
  { href: "/app/clients", label: "Clients" },
  { href: "/app/reports", label: "Reports" },
  { href: "/app/compare", label: "Compare" },
  { href: "/app/demo", label: "Demo control" },
];

export default async function AppLayout({ children }: LayoutProps<"/app">) {
  // Each page does its own requireUser() with its own path, so the login redirect can send
  // the visitor back to the page they asked for. Without a session the pages redirect and
  // render nothing of the area.
  const user = await currentUser();
  if (!user) return <>{children}</>;
  return (
    <>
      <header className="sticky top-0 z-10 border-b border-border bg-bg/70 backdrop-blur-[12px]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 pt-3">
          <div className="flex items-center gap-3">
            <Link href="/app" className="flex items-center gap-2.5 font-display text-lg font-bold">
              <span className="[&>svg]:h-6 [&>svg]:w-6">
                <Logo />
              </span>
              FedUp
            </Link>
            <Chip tone="violet">Internal area</Chip>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <Link href="/" className="text-text-3 hover:text-text">
              Project site &#8599;
            </Link>
            <form action={logout} className="flex items-center gap-3">
              <span className="text-text-2">{user}</span>
              <button type="submit" className={`${buttonClass("secondary")} min-h-11!`}>
                Sign out
              </button>
            </form>
          </div>
        </div>
        <nav
          aria-label="Internal area"
          className="mx-auto flex max-w-6xl gap-1.5 overflow-x-auto px-6 py-3 [scrollbar-width:thin]"
        >
          {tabs.map((t) => (
            <NavLink key={t.href} href={t.href} exact={t.exact} variant="tab">
              {t.label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-8">{children}</main>
    </>
  );
}
