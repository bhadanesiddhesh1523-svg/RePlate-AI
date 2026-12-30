"use client";

import { useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ErrorState } from "@/components/ui/state-notice";
import { apiFetch } from "@/lib/api-client";

interface ChatResponse {
  answer: string;
  topic: string;
  ai_used: boolean;
  fallback_used: boolean;
  refused: boolean;
  model_id: string | null;
}

export function HelpAssistantPanel() {
  const tErr = useTranslations("states.error");
  const activeLocale = useLocale();
  const initialLang: "en" | "hi" | "mr" =
    activeLocale === "hi" || activeLocale === "mr" ? activeLocale : "en";
  const [language, setLanguage] = useState<"en" | "hi" | "mr">(initialLang);
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<ChatResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);

  const handleAsk = async (e: FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    setError(null);
    try {
      const res = await apiFetch<ChatResponse>("/api/v1/ai/chat", {
        method: "POST",
        body: JSON.stringify({ message: question, language }),
      });
      setReply(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("aiAssistantDesc"));
    } finally {
      setAsking(false);
    }
  };

  return (
    <section
      aria-label="Multilingual help assistant"
      className="rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
        <div>
          <h2 className="font-display text-lg font-bold tracking-tight">
            Platform help assistant
          </h2>
          <p className="text-xs text-fg-muted">
            Answers from approved RescueBite rules (en / hi / mr). Never checks food safety or shares private records.
          </p>
        </div>
        <select
          aria-label="Assistant language"
          value={language}
          onChange={(e) => setLanguage(e.target.value as "en" | "hi" | "mr")}
          className="min-h-11 rounded-[6px] border border-border-strong bg-bg px-2 font-mono text-xs"
        >
          <option value="en">EN</option>
          <option value="hi">हिं (HI)</option>
          <option value="mr">मरा (MR)</option>
        </select>
      </div>

      <form onSubmit={handleAsk} className="mt-3 flex flex-wrap items-end gap-2">
        <div className="min-w-56 flex-1">
          <Input
            label="Ask how RescueBite works"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g. How do handover OTP codes work?"
          />
        </div>
        <Button type="submit" variant="secondary" disabled={asking}>
          {asking ? "Checking..." : "Ask"}
        </Button>
      </form>

      {error && (
        <div className="mt-3">
          <ErrorState title="Assistant unavailable." description={error} />
        </div>
      )}

      {reply && (
        <div
          lang={language}
          className="mt-3 rounded-[2px] border border-border bg-bg-sunk p-3 text-sm text-fg"
        >
          <p className="leading-relaxed">{reply.answer}</p>
          <p className="mt-1 font-mono text-xs text-fg-muted">
            topic={reply.topic} ·{" "}
            {reply.refused
              ? "refused by policy"
              : reply.ai_used
              ? `model=${reply.model_id}`
              : "offline help fallback"}
          </p>
        </div>
      )}
    </section>
  );
}
