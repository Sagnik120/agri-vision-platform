"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen, ChevronDown, Cloud, ExternalLink, Globe2, History, Loader2, MessageSquarePlus, MessagesSquare, Mic, ScanLine,
  SendHorizontal, ShieldCheck, Sparkles, Wrench,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/card";
import { saathiApi } from "@/core/api/farm-cycle";
import type { SaathiReply, SaathiSource } from "@/core/farm-cycle-types";
import type { MessageKey } from "@/core/i18n";
import { PageHeader } from "@/features/farm-cycle/page-header";
import { useListener } from "@/features/voice/speech";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";

interface Turn { role: "user" | "assistant"; content: string; reply?: Partial<SaathiReply> }

const STARTERS: Record<"en" | "hi", string[]> = {
  en: ["Which crop should I grow this season?", "How can I increase my farm income?", "Wheat price in my mandi",
       "Will it rain this week?", "Which government schemes can I get?", "My tomato leaves have brown spots"],
  hi: ["इस मौसम में कौन सी फसल उगाऊं?", "खेती से कमाई कैसे बढ़ाएं?", "मेरी मंडी में गेहूं का भाव",
       "क्या इस हफ्ते बारिश होगी?", "मुझे कौन सी सरकारी योजनाएं मिल सकती हैं?", "टमाटर के पत्तों पर भूरे धब्बे हैं"],
};

function byKey(answeredBy = ""): { key: MessageKey; icon: typeof BookOpen; tone: "leaf" | "ochre" | "amber" | "neutral" } {
  if (answeredBy.includes("google-search")) return { key: "saathi.by.web", icon: Globe2, tone: "ochre" };
  if (answeredBy.startsWith("tool:")) return { key: "saathi.by.tool", icon: Wrench, tone: "leaf" };
  if (answeredBy === "abstain") return { key: "saathi.by.abstain", icon: ShieldCheck, tone: "amber" };
  if (answeredBy.startsWith("gemini") || answeredBy.startsWith("qwen")) return { key: "saathi.by.ai", icon: Sparkles, tone: "leaf" };
  return { key: "saathi.by.kb", icon: BookOpen, tone: "neutral" };
}

function Sources({ sources }: { sources: SaathiSource[] }) {
  const { t } = useI18n();
  if (!sources.length) return null;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-1.5">
      <span className="text-xs font-bold text-ink-3">{t("saathi.sources")}:</span>
      {sources.map((s) =>
        s.url ? (
          <a key={s.id} href={s.url} target="_blank" rel="noreferrer noopener"
             className="inline-flex items-center gap-1 rounded-full border border-line bg-paper px-2 py-0.5 text-xs font-semibold text-leaf hover:bg-leaf-50">
            {s.title.slice(0, 40)} <ExternalLink className="size-3" />
          </a>
        ) : (
          <span key={s.id} className="rounded-full border border-line bg-paper px-2 py-0.5 text-xs font-semibold text-ink-2">{s.title.slice(0, 40)}</span>
        ),
      )}
    </div>
  );
}

function Trace({ reply }: { reply: Partial<SaathiReply> }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  if (!reply.trace?.length) return null;
  return (
    <div className="mt-2">
      <button onClick={() => setOpen((o) => !o)} className="inline-flex items-center gap-1 text-xs font-bold text-ink-3 hover:text-ink">
        {t("saathi.how")} <ChevronDown className={cn("size-3.5 transition-transform", open && "rotate-180")} />
      </button>
      <AnimatePresence>
        {open && (
          <motion.ol initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}
                     className="mt-2 space-y-1 overflow-hidden border-l-2 border-leaf-100 pl-3 text-xs text-ink-2">
            {reply.trace.map((s, i) => (
              <li key={i}>
                <span className="font-bold">{t(`saathi.step.${s.step}` as MessageKey)}</span>
                {s.query && <span className="text-ink-3"> — “{s.query}”</span>}
                {s.step === "retrieve" && <span className={s.ok ? "text-leaf" : "text-amber"}> · {s.ok ? "✓" : s.reason}</span>}
                {s.step === "web_search" && <span className={s.ok ? "text-leaf" : "text-amber"}> · {s.ok ? `${s.sources} sources` : s.reason}</span>}
              </li>
            ))}
            {reply.latency_ms != null && <li className="text-ink-3">{Math.round(reply.latency_ms)} ms · {reply.intent} · {reply.answered_by}</li>}
          </motion.ol>
        )}
      </AnimatePresence>
    </div>
  );
}

function Bubble({ turn }: { turn: Turn }) {
  const { t, n } = useI18n();
  if (turn.role === "user") {
    return <div className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-leaf px-4 py-2.5 text-paper">{turn.content}</div>;
  }
  const r = turn.reply ?? {};
  const b = byKey(r.answered_by);
  return (
    <div className="max-w-[92%]">
      <Card className="rounded-2xl rounded-bl-md p-4">
        {r.answered_by && <Badge tone={b.tone} className="mb-2"><b.icon /> {t(b.key)}</Badge>}
        <div className="leading-relaxed whitespace-pre-line text-ink">{n(turn.content)}</div>
        {r.intent === "disease" && (
          <Button href="/diagnose" size="sm" variant="soft" className="mt-3"><ScanLine /> {t("nav.diagnose")}</Button>
        )}
        <Sources sources={r.sources ?? []} />
        <Trace reply={r} />
      </Card>
    </div>
  );
}

export function SaathiView() {
  const { t, lang } = useI18n();
  const qc = useQueryClient();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [session, setSession] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [showHistory, setShowHistory] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const listener = useListener();
  const status = useQuery({ queryKey: ["saathi-status"], queryFn: saathiApi.status, staleTime: 60_000 });
  const sessions = useQuery({ queryKey: ["saathi-sessions"], queryFn: saathiApi.sessions });

  const send = useMutation({
    mutationFn: (text: string) => saathiApi.chat(text, lang, session),
    onSuccess: (r) => {
      setSession(r.session_id);
      setTurns((ts) => [...ts, { role: "assistant", content: r.answer, reply: r }]);
      qc.invalidateQueries({ queryKey: ["saathi-sessions"] });
    },
    onError: (e: Error) => setTurns((ts) => [...ts, { role: "assistant", content: e.message || t("common.error") }]),
  });

  useEffect(() => endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }), [turns, send.isPending]);

  const submit = (text: string) => {
    const msg = text.trim();
    if (!msg || send.isPending) return;
    setTurns((ts) => [...ts, { role: "user", content: msg }]);
    setInput("");
    send.mutate(msg);
  };

  const openSession = async (id: string) => {
    const s = await saathiApi.session(id);
    setSession(id);
    setTurns(s.messages.map((m) => ({ role: m.role, content: m.content, reply: m.meta ? { answered_by: m.meta.answered_by, sources: m.meta.sources ?? [], intent: m.meta.intent } : undefined })));
    setShowHistory(false);
  };

  const speak = async () => {
    const out = await listener.listen(lang);
    if ("text" in out && out.text) submit(out.text);
  };

  return (
    <div className="mx-auto flex max-w-4xl flex-col">
      <PageHeader icon={MessagesSquare} title={t("saathi.title")} subtitle={t("saathi.subtitle")}
        action={
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => setShowHistory((s) => !s)}><History /> {t("saathi.history")}</Button>
            <Button variant="soft" size="sm" onClick={() => { setTurns([]); setSession(null); }}><MessageSquarePlus /> {t("saathi.newChat")}</Button>
          </div>
        } />

      {status.data && !status.data.gemini && (
        <p className="mb-4 flex items-center gap-2 rounded-xl bg-paper-2 px-4 py-2 text-sm text-ink-2"><Cloud className="size-4" /> {t("saathi.offlineMode")}</p>
      )}

      {showHistory && (
        <Card className="mb-4 max-h-64 overflow-y-auto p-2">
          {(sessions.data?.sessions ?? []).map((s) => (
            <button key={s.session_id} onClick={() => openSession(s.session_id)}
                    className="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-paper-2">
              <span className="truncate font-semibold">{s.title}</span>
              <span className="shrink-0 text-xs text-ink-3">{s.updated_at.slice(0, 10)}</span>
            </button>
          ))}
          {!sessions.data?.sessions.length && <p className="px-3 py-2 text-sm text-ink-3">—</p>}
        </Card>
      )}

      <div className="flex min-h-[50vh] flex-col gap-4">
        {!turns.length && (
          <div className="py-6 text-center">
            <span className="mx-auto flex size-16 items-center justify-center rounded-2xl bg-leaf-50 text-leaf"><MessagesSquare className="size-8" /></span>
            <h2 className="mt-4 text-2xl font-medium">{t("saathi.emptyTitle")}</h2>
            <p className="mx-auto mt-2 max-w-md text-ink-2">{t("saathi.emptyBody")}</p>
            <div className="mt-6 flex flex-wrap justify-center gap-2">
              {STARTERS[lang].map((s) => (
                <button key={s} onClick={() => submit(s)} className="rounded-full border border-line bg-surface px-4 py-2 text-sm font-semibold text-ink-2 hover:border-leaf hover:text-leaf">{s}</button>
              ))}
            </div>
          </div>
        )}
        {turns.map((turn, i) => (
          <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex">
            <Bubble turn={turn} />
          </motion.div>
        ))}
        {send.isPending && (
          <p className="flex items-center gap-2 text-sm text-ink-3"><Loader2 className="size-4 animate-spin" /> {t("saathi.thinking")}</p>
        )}
        {!!turns.length && !send.isPending && (turns.at(-1)?.reply?.suggestions?.length ?? 0) > 0 && (
          <div className="flex flex-wrap gap-2">
            {turns.at(-1)!.reply!.suggestions!.map((s) => (
              <button key={s} onClick={() => submit(s)} className="rounded-full border border-line bg-surface px-3 py-1.5 text-sm text-ink-2 hover:text-leaf">{s}</button>
            ))}
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); submit(input); }}
            className="sticky bottom-24 mt-4 flex items-end gap-2 rounded-2xl border border-line bg-surface p-2 shadow-[var(--shadow-lift)] lg:bottom-4">
        <textarea value={input} onChange={(e) => setInput(e.target.value)} rows={1} maxLength={1000}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(input); } }}
                  placeholder={listener.listening ? listener.interim || "…" : t("saathi.placeholder")}
                  className="max-h-40 min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 outline-none" aria-label={t("saathi.placeholder")} />
        {listener.supported && (
          <Button type="button" variant={listener.listening ? "accent" : "ghost"} size="icon" onClick={speak} aria-label={t("saathi.listen")}><Mic /></Button>
        )}
        <Button type="submit" size="icon" disabled={!input.trim() || send.isPending} aria-label={t("saathi.send")}><SendHorizontal /></Button>
      </form>
    </div>
  );
}
