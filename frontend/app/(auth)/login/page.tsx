import Link from "next/link";
import { GoogleSignInButton } from "@/features/auth/google-signin-button";

export default function LoginPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6 py-16">
      <section className="flex flex-col gap-5 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-6">
        <div className="flex flex-col gap-1.5">
          <p className="font-mono text-xs uppercase tracking-wider text-fg-muted">
            RescueBite AI
          </p>
          <h1 className="font-display text-2xl font-bold tracking-tight text-fg">
            Sign in to coordinate pickups
          </h1>
          <p className="text-sm text-fg-muted">
            Use your Google account. Organization roles and approvals are verified by the server.
          </p>
        </div>

        <GoogleSignInButton />

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4 text-xs">
          <Link
            href="/demo"
            className="inline-flex min-h-10 items-center rounded-[6px] border-[1.5px] border-ink bg-turmeric px-3 font-semibold text-ink hover:bg-[#e3a314]"
          >
            Explore interactive DEMO
          </Link>
          <Link
            href="/"
            className="inline-flex min-h-10 items-center font-medium text-fg-muted underline underline-offset-4 hover:text-fg"
          >
            Back to overview
          </Link>
        </div>
      </section>
    </main>
  );
}
