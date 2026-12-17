import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { Logo } from "@/components/ui";
import { currentUser } from "@/lib/auth/guard";
import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "Sign in" };

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const next = (await searchParams).next;
  const target = typeof next === "string" ? next : "/app";
  if (await currentUser()) redirect(target.startsWith("/app") ? target : "/app");
  return (
    <section className="rounded-[28px] border border-border card-glass p-12 backdrop-blur-[16px] max-[400px]:p-6">
      <div className="flex items-center gap-2">
        <span className="[&>svg]:h-6 [&>svg]:w-6">
          <Logo />
        </span>
        <span className="font-display text-xl font-bold">FedUp</span>
      </div>
      <h1 className="mt-6 font-display text-[40px] font-semibold leading-[1.1]">
        Internal area
      </h1>
      <p className="mt-3 text-base text-text-2">
        Sign in to watch live rounds, manage runs and read reports.
      </p>
      <LoginForm next={target} />
      <p className="mt-5 text-[13px] text-text-3">
        After 5 failed attempts, sign-in is paused for 10 minutes.
      </p>
    </section>
  );
}
