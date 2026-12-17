import { FooterBar } from "@/components/footer-bar";
import { SiteHeader } from "@/components/site-header";

export default function PublicLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="flex flex-1 flex-col bg-bg font-sans text-[clamp(16px,1.1vw,19px)]">
      <SiteHeader />
      <main className="wrap w-full flex-1 py-12">{children}</main>
      <FooterBar />
    </div>
  );
}
