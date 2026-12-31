import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { LanguageSwitch } from "@/components/shell/language-switch";
import { GoogleSignInButton } from "@/features/auth/google-signin-button";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const [params, tLogin, tApp] = await Promise.all([
    searchParams,
    getTranslations("login"),
    getTranslations("app"),
  ]);

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 px-4 py-12 sm:px-6 sm:py-16">
      <div className="flex justify-end">
        <LanguageSwitch />
      </div>
      <section className="flex flex-col gap-5 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-6">
        <div className="flex flex-col gap-1.5">
          <p className="font-mono text-xs uppercase tracking-wider text-fg-muted">
            {tApp("name")} {tApp("aiTag")}
          </p>
          <h1 className="font-display text-2xl font-bold tracking-tight text-fg">
            {tLogin("title")}
          </h1>
          <p className="text-sm text-fg-muted">
            {tLogin("subtitle")}
          </p>
        </div>

        <GoogleSignInButton nextPath={params.next} />

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4 text-xs">
          <Link
            href="/demo"
            className="inline-flex min-h-10 items-center rounded-[6px] border-[1.5px] border-ink bg-turmeric px-3 font-semibold text-ink hover:bg-[#e3a314]"
          >
            {tLogin("exploreDemo")}
          </Link>
          <Link
            href="/"
            className="inline-flex min-h-10 items-center font-medium text-fg-muted underline underline-offset-4 hover:text-fg"
          >
            {tLogin("backHome")}
          </Link>
        </div>
      </section>
    </main>
  );
}
