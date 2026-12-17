"use client";

import { useActionState, useState } from "react";
import { login, type LoginState } from "./actions";

const field = `min-h-14 w-full rounded-[14px]! border border-border-strong bg-surface-input px-4 text-text placeholder:text-text-3`;

export function LoginForm({ next }: { next: string }) {
  const [state, action, pending] = useActionState<LoginState, FormData>(login, {});
  const [show, setShow] = useState(false);
  return (
    <form action={action} className="mt-8 flex flex-col gap-5">
      <input type="hidden" name="next" value={next} />
      <label className="flex flex-col gap-1.5 text-sm font-medium">
        <span>Username</span>
        <input name="username" autoComplete="username" required className={field} />
      </label>
      <label className="flex flex-col gap-1.5 text-sm font-medium">
        <span>Password</span>
        <span className="relative block">
          <input
            name="password"
            type={show ? "text" : "password"}
            autoComplete="current-password"
            required
            className={`${field} pr-[52px]`}
          />
          <button
            type="button"
            onClick={() => setShow((s) => !s)}
            aria-label={show ? "Hide password" : "Show password"}
            className={`absolute right-0 top-1/2 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-[14px]! bg-transparent text-text-3 hover:text-white`}
          >
            <svg viewBox="0 0 24 24" aria-hidden className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
              <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
              <circle cx="12" cy="12" r="3" />
              {show && <path d="M3 3l18 18" />}
            </svg>
          </button>
        </span>
      </label>
      {state.error && (
        <p
          role="alert"
          className="rounded-2xl border border-pink/40 bg-pink/8 px-3.5 py-2.5 text-sm text-pink"
        >
          {state.error}
        </p>
      )}
      <button
        type="submit"
        disabled={pending}
        className={`min-h-14 w-full rounded-full! border-0 bg-[image:var(--gradient-brand)] font-semibold text-white hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60`}
      >
        {pending ? "Signing in..." : "Sign in"}
      </button>
    </form>
  );
}
