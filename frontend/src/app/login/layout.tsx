import { Inter, Space_Grotesk } from "next/font/google";
import Link from "next/link";

// Only the login page uses these two fonts; the rest of the site keeps Stolzl.
const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-space-grotesk",
  display: "swap",
});
const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-inter",
  display: "swap",
});

export default function LoginLayout({ children }: LayoutProps<"/login">) {
  return (
    <main
      className={`${spaceGrotesk.variable} ${inter.variable} relative flex min-h-screen w-full flex-1 items-center justify-center overflow-hidden bg-[#06060C] px-6 py-12 font-[family-name:var(--font-inter)] text-base leading-[1.6] text-[#F2F2F7]`}
    >
      {/* A soft glowing ring behind the card. */}
      <div
        aria-hidden
        className="pointer-events-none absolute left-1/2 top-1/2 aspect-square w-[min(920px,94vh,150vw)] -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-[rgba(185,176,255,0.45)] shadow-[0_0_120px_rgba(139,124,255,0.25),inset_0_0_120px_rgba(77,139,255,0.15)]"
      />
      <div className="relative w-full max-w-[520px]">
        <Link
          href="/"
          className="text-sm text-[#B9B0FF] hover:text-white focus-visible:outline-2! focus-visible:outline-offset-2! focus-visible:outline-[#8B7CFF]!"
        >
          &larr; Back to the project site
        </Link>
        <div className="mt-4">{children}</div>
      </div>
    </main>
  );
}
