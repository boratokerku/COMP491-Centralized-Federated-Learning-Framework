import { FooterBar } from "@/components/footer-bar";
import { SiteHeader } from "@/components/site-header";
import { inter, spaceGrotesk } from "@/lib/fonts";

export default function PublicLayout({ children }: LayoutProps<"/">) {
  return (
    <div
      className={`${spaceGrotesk.variable} ${inter.variable} flex flex-1 flex-col bg-[#06060C] text-[clamp(16px,1.1vw,19px)] font-[family-name:var(--font-inter)]`}
    >
      <SiteHeader />
      <main className="wrap w-full flex-1 py-12">{children}</main>
      <FooterBar />
    </div>
  );
}
