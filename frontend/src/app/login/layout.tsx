import Link from "next/link";

export default function LoginLayout({ children }: LayoutProps<"/login">) {
  return (
    <main
      className={`relative flex min-h-screen w-full flex-1 items-center justify-center overflow-hidden bg-bg px-6 py-12 font-sans text-base leading-[1.6] text-text`}
    >
      {/* A soft glowing ring behind the card. */}
      <div
        aria-hidden
        className="pointer-events-none absolute left-1/2 top-1/2 aspect-square w-[min(920px,94vh,150vw)] -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-link/45 shadow-[0_0_120px_color-mix(in_srgb,var(--accent)_25%,transparent),inset_0_0_120px_color-mix(in_srgb,var(--accent-2)_15%,transparent)]"
      />
      <div className="relative w-full max-w-[520px]">
        <Link
          href="/"
          className="text-sm text-link hover:text-white"
        >
          &larr; Back to the project site
        </Link>
        <div className="mt-4">{children}</div>
      </div>
    </main>
  );
}
