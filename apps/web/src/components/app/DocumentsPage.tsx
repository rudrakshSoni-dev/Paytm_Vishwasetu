"use client";

import { AnimatePresence, motion } from "motion/react";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useRef, useState } from "react";
import { IncomeEditor, ObligationEditor } from "@/components/onboarding/Editors";
import { Button } from "@/components/ui/Button";
import { useApi } from "@/hooks/use-api";
import { api } from "@/lib/api/client";
import type { DocumentDetail, DocumentOut, IncomeInput, ObligationInput } from "@/lib/api/models";
import { cn } from "@/lib/cn";
import { PageHeader } from "./AppShell";
import { useWorkspace } from "./workspace";

const ACCEPT = "application/pdf,image/png,image/jpeg,image/webp";
const SAMPLES = [
  { file: "tuition_invoice_london.pdf", label: "Tuition invoice · London" },
  { file: "rent_agreement_london.pdf", label: "Rent agreement · London" },
  { file: "education_loan_sanction.pdf", label: "Loan sanction letter" },
  { file: "offer_letter_toronto.pdf", label: "Offer letter · Toronto" },
  { file: "payslip_dubai.png", label: "Payslip · Dubai (scan)" },
];

export function DocumentsPage() {
  const t = useTranslations("docs");
  const { data: docs, reload } = useApi<DocumentOut[]>("/documents");
  const [selected, setSelected] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Keep polling while anything is still being read.
  useEffect(() => {
    if (!docs?.some((d) => d.status === "processing" || d.status === "uploaded")) return;
    const h = setInterval(() => void reload(), 2500);
    return () => clearInterval(h);
  }, [docs, reload]);

  async function upload(file: File) {
    setError(null);
    if (file.size > 10 * 1024 * 1024) return setError(t("limits"));
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const doc = await api<DocumentOut>("/documents", { method: "POST", body: form });
      await reload();
      setSelected(doc.id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
    }
  }

  async function uploadSample(name: string) {
    const res = await fetch(`/samples/${name}`);
    const blob = await res.blob();
    await upload(new File([blob], name, { type: blob.type }));
  }

  return (
    <div>
      <PageHeader kicker={t("kicker")} title={t("title")} body={t("body")} />
      <div className="grid gap-px bg-line xl:grid-cols-[380px_minmax(0,1fr)]">
        <aside className="space-y-8 bg-ink-950 px-5 py-8 md:px-8">
          <Dropzone onFile={upload} busy={uploading} />
          <div>
            <p className="text-[12px] text-fg-faint">{t("samples")}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {SAMPLES.map((s) => (
                <button
                  key={s.file}
                  onClick={() => void uploadSample(s.file)}
                  disabled={uploading}
                  className="rounded-full border border-line px-2.5 py-1 text-[11px] text-fg-muted transition-colors hover:border-blue/50 hover:text-fg disabled:opacity-40"
                >
                  {s.label}
                </button>
              ))}
            </div>
          </div>
          {error && <p className="text-[13px] text-negative">{error}</p>}
          <div>
            <h2 className="text-[12px] uppercase tracking-[0.16em] text-fg-faint">{t("library")}</h2>
            {!docs?.length ? (
              <p className="mt-4 text-[14px] text-fg-faint">{t("empty")}</p>
            ) : (
              <ul className="mt-3 divide-y divide-line">
                <AnimatePresence initial={false}>
                  {docs.map((d) => (
                    <motion.li key={d.id} layout initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }}>
                      <button
                        onClick={() => setSelected(d.id)}
                        className={cn("flex w-full items-center gap-3 py-3 text-left transition-colors", selected === d.id ? "text-fg" : "text-fg-muted hover:text-fg")}
                      >
                        <DocGlyph status={d.status} />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[14px]">{d.filename}</span>
                          <span className="block truncate text-[11px] text-fg-faint">
                            {d.doc_type ? t(`types.${d.doc_type}` as never) : "—"} · {t(`status.${d.status}`)}
                          </span>
                        </span>
                      </button>
                    </motion.li>
                  ))}
                </AnimatePresence>
              </ul>
            )}
          </div>
        </aside>
        <section className="min-h-[60vh] bg-ink-950">
          {selected ? (
            <DocumentReview key={selected} id={selected} onChanged={() => void reload()} onDeleted={() => { setSelected(null); void reload(); }} />
          ) : (
            <div className="flex min-h-[60vh] items-center justify-center px-8 text-center text-[14px] text-fg-faint">{t("body")}</div>
          )}
        </section>
      </div>
    </div>
  );
}

function Dropzone({ onFile, busy }: { onFile: (f: File) => void; busy: boolean }) {
  const t = useTranslations("docs");
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const f = e.dataTransfer.files[0];
        if (f) onFile(f);
      }}
      className={cn(
        "relative flex flex-col items-center justify-center rounded-2xl border border-dashed px-6 py-10 text-center transition-colors duration-300",
        over ? "border-blue bg-blue/[0.06]" : "border-line-strong",
      )}
    >
      <svg viewBox="0 0 24 24" className="size-7 text-blue" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden>
        <path d="M12 16V4m0 0-4 4m4-4 4 4M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <button type="button" onClick={() => input.current?.click()} className="mt-4 text-[14px] text-fg hover:text-blue" disabled={busy}>
        {busy ? t("uploading") : t("drop")}
      </button>
      <p className="mt-1 text-[11px] text-fg-faint">{t("limits")}</p>
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        className="sr-only"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onFile(f);
          e.target.value = "";
        }}
      />
    </div>
  );
}

function DocGlyph({ status }: { status: DocumentOut["status"] }) {
  return (
    <span className="relative flex size-8 shrink-0 items-center justify-center rounded-lg border border-line">
      <span
        className={cn(
          "size-1.5 rounded-full",
          status === "confirmed" && "bg-positive",
          status === "extracted" && "bg-blue",
          status === "failed" && "bg-negative",
          (status === "processing" || status === "uploaded") && "animate-pulse bg-warning",
        )}
      />
    </span>
  );
}

function DocumentReview({ id, onChanged, onDeleted }: { id: string; onChanged: () => void; onDeleted: () => void }) {
  const t = useTranslations("docs");
  const { refresh, overview } = useWorkspace();
  const [detail, setDetail] = useState<DocumentDetail | null>(null);
  const [obligations, setObligations] = useState<ObligationInput[]>([]);
  const [incomes, setIncomes] = useState<IncomeInput[]>([]);
  const [hovered, setHovered] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const d = await api<DocumentDetail>(`/documents/${id}`);
    setDetail(d);
    if (d.extraction) {
      setObligations(d.extraction.suggested_obligations);
      setIncomes(d.extraction.suggested_incomes ?? []);
    }
    return d;
  }, [id]);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      const d = await load().catch(() => null);
      if (d && (d.document.status === "processing" || d.document.status === "uploaded")) timer = setTimeout(tick, 2500);
      else onChanged();
    };
    void tick();
    return () => clearTimeout(timer);
  }, [load, onChanged]);

  async function confirm() {
    setBusy(true);
    try {
      await api(`/documents/${id}/confirm`, { method: "POST", body: { obligations, incomes } });
      setDone(true);
      await Promise.all([load(), refresh()]);
      onChanged();
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    await api(`/documents/${id}`, { method: "DELETE" });
    onDeleted();
  }

  if (!detail) return <p className="px-10 py-10 text-fg-faint">…</p>;
  const doc = detail.document;
  const ex = detail.extraction;
  const reading = doc.status === "processing" || doc.status === "uploaded";
  const hoveredField = ex?.fields.find((f) => f.name === hovered);
  const isImage = doc.mime_type.startsWith("image/");
  const currency = overview?.base_currency ?? "GBP";

  return (
    <div className="grid gap-px bg-line lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div className="bg-ink-950 px-5 py-8 md:px-8">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-[11px] uppercase tracking-[0.16em] text-blue">{doc.doc_type ? t(`types.${doc.doc_type}` as never) : t(`status.${doc.status}`)}</p>
            <h2 className="mt-1 truncate font-serif text-[1.6rem]">{doc.filename}</h2>
            {doc.ocr_method && (
              <p className="mt-1 text-[12px] text-fg-faint">
                {t("ocr", {
                  method: t(`methods.${doc.ocr_method}` as never),
                  confidence: Math.round(Number(doc.ocr_confidence ?? 0)),
                  pages: doc.page_count ?? 1,
                })}
              </p>
            )}
          </div>
          <button onClick={remove} className="shrink-0 text-[12px] text-fg-faint hover:text-negative">
            {t("delete")}
          </button>
        </div>
        <div className="relative mt-6 overflow-hidden rounded-xl border border-line bg-white/[0.02]">
          {reading && <ScanOverlay />}
          {(isImage && detail.preview_url ? [detail.preview_url] : detail.page_urls).map((src, i) => (
            <div key={src} className="relative border-b border-line last:border-b-0">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={src} alt={`${doc.filename} · ${t("page", { n: i + 1 })}`} className="block w-full" />
              {hoveredField?.bbox && (hoveredField.page ?? 1) === i + 1 && <BboxHighlight bbox={hoveredField.bbox} />}
            </div>
          ))}
          {!isImage && detail.page_urls.length === 0 && <div className="aspect-[1/1.3] w-full" />}
        </div>
        {doc.error && <p className="mt-4 text-[13px] text-negative">{doc.error}</p>}
      </div>

      <div className="bg-ink-950 px-5 py-8 md:px-8">
        {reading ? (
          <ReadingState />
        ) : ex ? (
          <>
            {ex.summary && <p className="text-[15px] leading-relaxed text-fg/90">{ex.summary}</p>}
            <h3 className="mt-8 text-[12px] uppercase tracking-[0.16em] text-fg-faint">{t("fields")}</h3>
            <ul className="mt-3 divide-y divide-line border-y border-line">
              {ex.fields.map((f, i) => (
                <motion.li
                  key={f.name}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.05 }}
                  onMouseEnter={() => setHovered(f.name)}
                  onMouseLeave={() => setHovered(null)}
                  className="group py-3"
                >
                  <div className="flex items-baseline justify-between gap-4">
                    <span className="text-[12px] text-fg-faint">{f.label}</span>
                    <span className="num text-right text-[14px] text-fg">{String(f.value ?? "—")}</span>
                  </div>
                  <div className="mt-1.5 flex items-center gap-3">
                    <span className="h-0.5 w-16 overflow-hidden rounded-full bg-line">
                      <span
                        className={cn("block h-full rounded-full", f.confidence >= 0.85 ? "bg-positive" : f.confidence >= 0.6 ? "bg-warning" : "bg-negative")}
                        style={{ width: `${Math.round(f.confidence * 100)}%` }}
                      />
                    </span>
                    {f.snippet && (
                      <span className="truncate font-mono text-[10.5px] text-fg-faint transition-colors group-hover:text-fg-muted">
                        {f.page ? `${t("page", { n: f.page })} · ` : ""}“{f.snippet}”
                      </span>
                    )}
                  </div>
                </motion.li>
              ))}
            </ul>

            {(obligations.length > 0 || incomes.length > 0) && (
              <div className="mt-10">
                <h3 className="font-serif text-[1.4rem]">{t("suggested")}</h3>
                <p className="mt-1 text-[13px] text-fg-faint">{t("suggestedBody")}</p>
                <div className="mt-4">
                  {obligations.length > 0 && <ObligationEditor value={obligations} onChange={setObligations} currency={currency} />}
                  {incomes.length > 0 && (
                    <div className="mt-6">
                      <IncomeEditor value={incomes} onChange={setIncomes} currency={currency} />
                    </div>
                  )}
                </div>
                <div className="mt-6">
                  {done || ex.confirmed_at ? (
                    <p className="text-[14px] text-positive">✓ {t("confirmed")}</p>
                  ) : (
                    <Button size="lg" onClick={confirm} disabled={busy}>
                      {t("confirm")}
                    </Button>
                  )}
                </div>
              </div>
            )}
          </>
        ) : null}
      </div>
    </div>
  );
}

/** A soft scanning beam over the preview while OCR runs. */
function ScanOverlay() {
  return (
    <motion.div
      className="pointer-events-none absolute inset-x-0 z-10 h-24 bg-gradient-to-b from-transparent via-blue/25 to-transparent"
      initial={{ top: "-10%" }}
      animate={{ top: ["-10%", "100%"] }}
      transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut" }}
    />
  );
}

function BboxHighlight({ bbox }: { bbox: number[] }) {
  // bbox is normalised [x0, y0, x1, y1] in 0..1 page coordinates.
  const [x0, y0, x1, y1] = bbox;
  return (
    <motion.span
      layoutId="bbox"
      className="absolute rounded-sm border-2 border-blue bg-blue/15 shadow-[0_0_0_4px_rgba(0,186,242,0.15)]"
      style={{ left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(y1 - y0) * 100}%` }}
    />
  );
}

function ReadingState() {
  const t = useTranslations("docs.status");
  return (
    <div className="space-y-4">
      <p className="text-[14px] text-fg-muted">{t("processing")}</p>
      {[0, 1, 2, 3, 4].map((i) => (
        <motion.div
          key={i}
          className="h-9 rounded-lg bg-white/[0.04]"
          animate={{ opacity: [0.4, 0.9, 0.4] }}
          transition={{ duration: 1.4, repeat: Infinity, delay: i * 0.12 }}
        />
      ))}
    </div>
  );
}
