import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getMessages } from "next-intl/server";
import {
  bricolageGrotesque,
  ibmPlexMono,
  ibmPlexSans,
  notoSansDevanagari,
} from "./fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "RePlate AI",
  description: "Smart Food Waste Redistribution. Every Meal Matters.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const locale = await getLocale();
  const messages = await getMessages();

  return (
    <html
      lang={locale}
      data-surface="paper"
      className={`${bricolageGrotesque.variable} ${ibmPlexSans.variable} ${ibmPlexMono.variable} ${notoSansDevanagari.variable}`}
    >
      <body className="min-h-screen bg-bg text-fg font-sans">
        <NextIntlClientProvider messages={messages}>
          {children}
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
