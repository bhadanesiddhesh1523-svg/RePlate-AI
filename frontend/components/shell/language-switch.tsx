"use client";

import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import type { AppLocale } from "@/i18n/routing";

const OPTIONS: Array<{ locale: AppLocale; label: string; langAttr: string }> = [
  { locale: "en", label: "EN", langAttr: "en" },
  { locale: "hi", label: "हिं", langAttr: "hi" },
  { locale: "mr", label: "मरा", langAttr: "mr" },
];

export function LanguageSwitch() {
  const activeLocale = useLocale() as AppLocale;
  const t = useTranslations("common");
  const router = useRouter();

  const handleSelect = (nextLocale: AppLocale) => {
    if (nextLocale === activeLocale) return;
    document.cookie = `NEXT_LOCALE=${nextLocale}; Path=/; Max-Age=31536000; SameSite=Lax`;
    router.refresh();
  };

  return (
    <div
      role="group"
      aria-label={t("language")}
      className="inline-flex items-center rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised p-0.5"
    >
      {OPTIONS.map((opt) => {
        const active = opt.locale === activeLocale;
        return (
          <button
            key={opt.locale}
            type="button"
            lang={opt.langAttr}
            aria-pressed={active}
            onClick={() => handleSelect(opt.locale)}
            className={`min-h-11 min-w-11 rounded-[4px] px-2.5 text-xs font-semibold transition-colors duration-150 ${
              active
                ? "bg-turmeric text-ink"
                : "bg-transparent text-fg-muted hover:bg-bg-sunk hover:text-fg"
            }`}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}
