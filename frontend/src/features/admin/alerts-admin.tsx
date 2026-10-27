"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BellRing, Radar, Send, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/card";
import { Input, Label, Select, Textarea } from "@/components/ui/field";
import { formatDate, parseDbDate } from "@/core/format";
import type { MessageKey } from "@/core/i18n";
import { useMeta } from "@/features/farm/queries";
import { useI18n } from "@/providers/language-provider";

import { type AdminAlertInput, adminApi, useAdminAlerts, useOverview } from "./api";

const EMPTY: AdminAlertInput = { region: null, domain: null, severity: "medium", title: "", message: "", title_hi: "", message_hi: "", days: 14 };
const TONE = { high: "brick", medium: "amber", low: "leaf" } as const;

export function AlertsAdminView() {
  const { t, lang, n, region, cond } = useI18n();
  const meta = useMeta();
  const list = useAdminAlerts();
  const overview = useOverview(7);
  const qc = useQueryClient();
  const [form, setForm] = useState<AdminAlertInput>(EMPTY);
  const set = <K extends keyof AdminAlertInput>(k: K, v: AdminAlertInput[K]) => setForm((f) => ({ ...f, [k]: v }));

  const create = useMutation({
    mutationFn: adminApi.createAlert,
    onSuccess: () => {
      toast.success(t("admin.alerts.published"));
      setForm(EMPTY);
      qc.invalidateQueries({ queryKey: ["admin", "alerts"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
  const remove = useMutation({
    mutationFn: adminApi.deleteAlert,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "alerts"] }),
    onError: (e: Error) => toast.error(e.message),
  });

  const suggestions = overview.data?.alerts ?? [];
  const draftFrom = (s: { condition: string; region: string; count: number }) =>
    setForm({
      ...EMPTY,
      region: meta.data?.regions.includes(s.region) ? s.region : null,
      severity: s.count >= 5 ? "high" : "medium",
      title: `${s.condition} reported nearby`,
      message: `${s.count} farms near you reported ${s.condition} this week. Inspect your farm today and isolate affected plants or animals.`,
    });

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-4xl font-medium">{t("admin.alerts.pageTitle")}</h1>
        <p className="mt-2 max-w-2xl text-ink-2">{t("admin.alerts.subtitle")}</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr]">
        <Card className="p-6">
          <h2 className="flex items-center gap-2 font-sans text-sm font-bold tracking-wide text-ink-2 uppercase"><BellRing className="size-4 text-leaf" /> {t("admin.alerts.new")}</h2>
          <form
            className="mt-5 space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate(form);
            }}
          >
            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <Label>{t("admin.alerts.region")}</Label>
                <Select value={form.region ?? ""} onChange={(e) => set("region", e.target.value || null)}>
                  <option value="">{t("admin.alerts.allRegions")}</option>
                  {meta.data?.regions.map((r) => <option key={r} value={r}>{region(r)}</option>)}
                </Select>
              </div>
              <div>
                <Label>{t("admin.alerts.domain")}</Label>
                <Select value={form.domain ?? ""} onChange={(e) => set("domain", (e.target.value || null) as AdminAlertInput["domain"])}>
                  <option value="">{t("admin.alerts.any")}</option>
                  <option value="crop">{t("common.crop")}</option>
                  <option value="livestock">{t("common.livestock")}</option>
                </Select>
              </div>
              <div>
                <Label>{t("admin.alerts.severity")}</Label>
                <Select value={form.severity} onChange={(e) => set("severity", e.target.value as AdminAlertInput["severity"])}>
                  {(["high", "medium", "low"] as const).map((s) => <option key={s} value={s}>{t(`alerts.severity.${s}` as MessageKey)}</option>)}
                </Select>
              </div>
            </div>
            <div>
              <Label>{t("admin.alerts.titleEn")}</Label>
              <Input required maxLength={120} value={form.title} onChange={(e) => set("title", e.target.value)} />
            </div>
            <div>
              <Label>{t("admin.alerts.messageEn")}</Label>
              <Textarea required rows={3} maxLength={600} value={form.message} onChange={(e) => set("message", e.target.value)} />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <Label>{t("admin.alerts.titleHi")}</Label>
                <Input lang="hi" maxLength={120} value={form.title_hi} onChange={(e) => set("title_hi", e.target.value)} />
              </div>
              <div>
                <Label>{t("admin.alerts.days")}</Label>
                <Input type="number" min={1} max={90} value={form.days} onChange={(e) => set("days", Number(e.target.value) || 14)} />
              </div>
            </div>
            <div>
              <Label>{t("admin.alerts.messageHi")}</Label>
              <Textarea lang="hi" rows={2} maxLength={600} value={form.message_hi} onChange={(e) => set("message_hi", e.target.value)} />
            </div>
            <Button type="submit" loading={create.isPending} className="w-full"><Send /> {t("admin.alerts.publish")}</Button>
          </form>
        </Card>

        <div className="space-y-6">
          {suggestions.length > 0 && (
            <Card className="p-6">
              <h2 className="flex items-center gap-2 font-sans text-sm font-bold tracking-wide text-ink-2 uppercase"><Radar className="size-4 text-brick" /> {t("admin.alerts.suggest")}</h2>
              <ul className="mt-4 space-y-2">
                {suggestions.map((s) => (
                  <li key={`${s.condition}-${s.region}`} className="flex items-center justify-between gap-3 rounded-xl bg-paper-2 px-3 py-2 text-sm">
                    <span className="min-w-0 truncate font-semibold">{cond(s.condition)} · {region(s.region)} · {n(s.count)}</span>
                    <Button size="sm" variant="soft" onClick={() => draftFrom(s)}>{t("admin.alerts.use")}</Button>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {list.isError ? (
            <ErrorState message={(list.error as Error).message} onRetry={() => list.refetch()} retryLabel={t("common.retry")} />
          ) : !list.data ? (
            <div className="skeleton h-40 w-full rounded-3xl" />
          ) : list.data.length === 0 ? (
            <EmptyState title={t("admin.alerts.empty")} />
          ) : (
            <div className="space-y-3">
              {list.data.map((a) => {
                const expired = !!a.expires_at && parseDbDate(a.expires_at) < new Date();
                return (
                  <Card key={a.id} className={expired ? "p-5 opacity-60" : "p-5"}>
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex flex-wrap gap-1.5">
                          <Badge tone={TONE[a.severity]}>{t(`alerts.severity.${a.severity}` as MessageKey)}</Badge>
                          <Badge>{a.region ? region(a.region) : t("admin.alerts.allRegions")}</Badge>
                          {expired ? <Badge>{t("admin.alerts.expired")}</Badge>
                            : a.expires_at && <Badge>{t("admin.alerts.expires", { date: n(formatDate(a.expires_at, lang, { day: "numeric", month: "short" })) })}</Badge>}
                        </div>
                        <p className="mt-2 font-semibold text-ink">{a.title}</p>
                        <p className="text-sm text-ink-2">{a.message}</p>
                        {a.title_hi && <p className="mt-1 text-sm text-ink-3" lang="hi">{a.title_hi}</p>}
                      </div>
                      <Button size="icon" variant="ghost" aria-label={t("admin.alerts.delete")} onClick={() => remove.mutate(a.id)}><Trash2 /></Button>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
