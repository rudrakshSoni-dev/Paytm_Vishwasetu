"use client";

import { AnimatePresence, motion } from "motion/react";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "@/components/ui/Button";
import { useApi } from "@/hooks/use-api";
import { api } from "@/lib/api/client";
import { streamSse, type SseEvent } from "@/lib/api/sse";
import { cn } from "@/lib/cn";
import { PageHeader } from "./AppShell";
import { useWorkspace } from "./workspace";

const AGENTS = ["orchestrator", "profile", "document", "planning", "forex", "compliance", "action"] as const;
type Agent = (typeof AGENTS)[number];

type NodeEvent = { node: Agent; status: "started" | "completed"; summary: string; latency_ms?: number; data?: unknown };
type Answer = {
  text: string;
  numbers_verified: boolean;
  citations: { rule_id: string; title: string; source_url: string }[];
  figures: { label: string; value: string | number; unit: string }[];
};
type ProposedAction = { id: string; type: "reminder" | "payment_draft" | "document_request"; title: string; description: string };
type Turn = {
  query: string;
  runId?: string;
  route?: { intent: string; agents: Agent[]; rationale: string };
  nodes: NodeEvent[];
  answer?: Answer;
  actions?: ProposedAction[];
  status: "running" | "awaiting_approval" | "completed" | "failed";
  error?: string;
  approved?: boolean;
};
type RunSummary = { id: string; query: string; intent: string | null; status: string; created_at: string };
type AuditRow = { node: string; event: string; model: string | null; latency_ms: number | null; tokens_in: number | null; tokens_out: number | null; created_at: string };

export function PlannerPage() {
  const t = useTranslations("planner");
  const params = useSearchParams();
  const { me, refresh } = useWorkspace();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState(params.get("q") ?? "");
  const [threadId, setThreadId] = useState<string | undefined>();
  const [busy, setBusy] = useState(false);
  const { data: history, reload: reloadHistory } = useApi<RunSummary[]>("/agents/runs");
  const scroller = useRef<HTMLDivElement>(null);
  const segment = me?.profile.segment === "nri" ? "nri" : "student";
  const suggestions = t.raw(`suggestions.${segment}`) as string[];

  const patchLast = useCallback((fn: (t: Turn) => Turn) => setTurns((ts) => ts.map((x, i) => (i === ts.length - 1 ? fn(x) : x))), []);

  const handle = useCallback(
    (e: SseEvent) => {
      const d = e.data as Record<string, unknown>;
      switch (e.event) {
        case "run":
          setThreadId(d.thread_id as string);
          patchLast((x) => ({ ...x, runId: d.run_id as string }));
          break;
        case "route":
          patchLast((x) => ({ ...x, route: d as Turn["route"] }));
          break;
        case "node":
          patchLast((x) => ({ ...x, nodes: [...x.nodes, d as unknown as NodeEvent] }));
          break;
        case "answer":
          patchLast((x) => ({ ...x, answer: d as unknown as Answer }));
          break;
        case "approval_required":
          patchLast((x) => ({ ...x, actions: (d.actions as ProposedAction[]) ?? [] }));
          break;
        case "done":
          patchLast((x) => ({ ...x, status: (d.status as Turn["status"]) ?? "completed" }));
          break;
        case "error":
          patchLast((x) => ({ ...x, status: "failed", error: String(d.message ?? d) }));
          break;
      }
    },
    [patchLast],
  );

  async function ask(query: string) {
    if (!query.trim() || busy) return;
    setBusy(true);
    setInput("");
    setTurns((ts) => [...ts, { query, nodes: [], status: "running" }]);
    try {
      await streamSse("/agents/run", { query, thread_id: threadId }, handle);
    } catch (err) {
      patchLast((x) => ({ ...x, status: "failed", error: (err as Error).message }));
    } finally {
      setBusy(false);
      void reloadHistory();
    }
  }

  async function approve(turn: Turn, ids: string[]) {
    if (!turn.runId) return;
    setBusy(true);
    try {
      await streamSse(`/agents/runs/${turn.runId}/resume`, { approved_action_ids: ids }, handle);
      patchLast((x) => ({ ...x, approved: true }));
      await refresh();
    } catch (err) {
      patchLast((x) => ({ ...x, error: (err as Error).message }));
    } finally {
      setBusy(false);
      void reloadHistory();
    }
  }

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [turns]);

  const current = turns.at(-1);

  return (
    <div className="flex min-h-dvh flex-col">
      <PageHeader kicker={t("kicker")} title={t("title")} body={t("body")} />
      <div className="grid flex-1 gap-px bg-line xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <section className="flex min-h-[70vh] flex-col bg-ink-950">
          <div ref={scroller} className="flex-1 space-y-10 overflow-y-auto px-5 py-8 md:px-10">
            {turns.length === 0 && (
              <div className="space-y-2">
                {suggestions.map((s) => (
                  <button
                    key={s}
                    onClick={() => void ask(s)}
                    className="block w-full rounded-xl border border-line px-4 py-3 text-left text-[14px] text-fg-muted transition-colors hover:border-blue/40 hover:text-fg"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
            {turns.map((turn, i) => (
              <TurnView key={i} turn={turn} onApprove={(ids) => approve(turn, ids)} busy={busy} />
            ))}
          </div>
          <form
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              void ask(input);
            }}
            className="sticky bottom-0 flex items-end gap-3 border-t border-line bg-ink-950/95 px-5 py-4 backdrop-blur md:px-10"
          >
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void ask(input);
                }
              }}
              rows={1}
              placeholder={t("placeholder")}
              className="max-h-40 min-h-11 flex-1 resize-none border-b border-line-strong bg-transparent py-2.5 text-[15px] placeholder:text-fg-faint focus:border-blue focus:outline-none"
            />
            <Button type="submit" disabled={busy || !input.trim()}>
              {t("send")}
            </Button>
          </form>
        </section>
        <aside className="space-y-px bg-line">
          <RunPanel key={current?.runId ?? "idle"} turn={current} />
          <History items={history ?? []} />
        </aside>
      </div>
    </div>
  );
}

function TurnView({ turn, onApprove, busy }: { turn: Turn; onApprove: (ids: string[]) => void; busy: boolean }) {
  const t = useTranslations("planner");
  return (
    <div>
      <p className="text-[11px] uppercase tracking-[0.16em] text-fg-faint">{t("you")}</p>
      <p className="mt-1.5 font-serif text-[1.45rem] leading-snug">{turn.query}</p>
      <div className="mt-6 border-l border-blue/40 pl-5">
        <p className="text-[11px] uppercase tracking-[0.16em] text-blue">{t("setu")}</p>
        {turn.answer ? (
          <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="prose-vs mt-2">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{turn.answer.text}</ReactMarkdown>
          </motion.div>
        ) : turn.status === "failed" ? (
          <p className="mt-2 text-[14px] text-negative">{turn.error}</p>
        ) : (
          <Thinking nodes={turn.nodes} />
        )}
        {turn.answer && (
          <>
            {turn.answer.figures.length > 0 && (
              <dl className="mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-3">
                {turn.answer.figures.map((f) => (
                  <div key={f.label} className="bg-ink-950 px-3.5 py-3">
                    <dt className="text-[11px] text-fg-faint">{f.label}</dt>
                    <dd className="num mt-1 text-[15px]">
                      {f.value} <span className="text-[11px] text-fg-faint">{f.unit}</span>
                    </dd>
                  </div>
                ))}
              </dl>
            )}
            <p className={cn("mt-4 flex items-center gap-2 text-[11px]", turn.answer.numbers_verified ? "text-positive" : "text-warning")}>
              <span className={cn("size-1.5 rounded-full", turn.answer.numbers_verified ? "bg-positive" : "bg-warning")} />
              {turn.answer.numbers_verified ? t("verified") : t("unverified")}
            </p>
            {turn.answer.citations.length > 0 && (
              <div className="mt-4">
                <p className="text-[11px] text-fg-faint">{t("citations")}</p>
                <ul className="mt-1.5 flex flex-wrap gap-1.5">
                  {turn.answer.citations.map((c) => (
                    <li key={c.rule_id}>
                      <a href={c.source_url} target="_blank" rel="noreferrer" title={c.title} className="num inline-block rounded-md border border-line px-2 py-1 font-mono text-[10px] text-fg-muted hover:border-blue/50 hover:text-fg">
                        {c.rule_id} ↗
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
        {turn.actions && turn.actions.length > 0 && <Approval actions={turn.actions} done={Boolean(turn.approved)} onApprove={onApprove} busy={busy} />}
      </div>
    </div>
  );
}

function Thinking({ nodes }: { nodes: NodeEvent[] }) {
  const t = useTranslations("intelligence.agents");
  const last = nodes.at(-1);
  return (
    <div className="mt-2 flex items-center gap-3 text-[13px] text-fg-muted">
      <span className="flex gap-1">
        {[0, 1, 2].map((i) => (
          <motion.span key={i} className="size-1.5 rounded-full bg-blue" animate={{ opacity: [0.2, 1, 0.2] }} transition={{ duration: 1, repeat: Infinity, delay: i * 0.15 }} />
        ))}
      </span>
      {last ? `${t(last.node)} · ${last.summary}` : "…"}
    </div>
  );
}

function Approval({ actions, done, onApprove, busy }: { actions: ProposedAction[]; done: boolean; onApprove: (ids: string[]) => void; busy: boolean }) {
  const t = useTranslations("planner");
  const [checked, setChecked] = useState<Set<string>>(() => new Set(actions.map((a) => a.id)));
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mt-6 rounded-2xl border border-blue/30 bg-blue/[0.04] p-5">
      <h4 className="font-serif text-[1.25rem]">{t("approvalTitle")}</h4>
      <p className="mt-1 text-[12px] text-fg-faint">{t("approvalBody")}</p>
      <ul className="mt-4 space-y-2">
        {actions.map((a) => (
          <li key={a.id}>
            <label className={cn("flex cursor-pointer items-start gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-white/[0.03]", done && "pointer-events-none opacity-60")}>
              <input
                type="checkbox"
                className="mt-1 size-4 accent-[#00baf2]"
                checked={checked.has(a.id)}
                onChange={() =>
                  setChecked((s) => {
                    const n = new Set(s);
                    if (n.has(a.id)) n.delete(a.id);
                    else n.add(a.id);
                    return n;
                  })
                }
              />
              <span>
                <span className="block text-[14px] text-fg">{a.title}</span>
                <span className="block text-[12px] text-fg-muted">{a.description}</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
      <div className="mt-4">
        {done ? (
          <p className="text-[13px] text-positive">✓ {t("approved")}</p>
        ) : (
          <Button onClick={() => onApprove([...checked])} disabled={busy}>
            {t("approve")}
          </Button>
        )}
      </div>
    </motion.div>
  );
}

/** Live view of the graph: which agents were routed, which are running, what each concluded. */
function RunPanel({ turn }: { turn?: Turn }) {
  const t = useTranslations("planner");
  const ta = useTranslations("intelligence.agents");
  const [audit, setAudit] = useState<AuditRow[] | null>(null);
  const [showAudit, setShowAudit] = useState(false);
  const routed = new Set<string>(["orchestrator", ...(turn?.route?.agents ?? [])]);
  const completed = new Set(turn?.nodes.filter((n) => n.status === "completed").map((n) => n.node));
  const running = new Set(turn?.nodes.filter((n) => n.status === "started" && !completed.has(n.node)).map((n) => n.node));

  async function loadAudit() {
    if (!turn?.runId) return;
    setShowAudit((s) => !s);
    if (!audit) setAudit((await api<{ audit: AuditRow[] }>(`/agents/runs/${turn.runId}`)).audit);
  }

  return (
    <section className="bg-ink-950 px-5 py-8 md:px-8">
      <div className="flex items-center justify-between">
        <h2 className="font-serif text-[1.5rem]">{t("run")}</h2>
        {turn?.runId && (
          <button onClick={loadAudit} className="text-[12px] text-blue hover:text-blue-soft">
            {t("audit")} {showAudit ? "↑" : "↓"}
          </button>
        )}
      </div>
      {!turn ? (
        <p className="mt-4 text-[13px] text-fg-faint">{t("idle")}</p>
      ) : (
        <>
          {turn.route && (
            <p className="mt-2 text-[12px] text-fg-faint">
              {t("routed", { agents: turn.route.agents.map((a) => ta(a)).join(", ") })} · <span className="num font-mono">{turn.route.intent}</span>
            </p>
          )}
          <ul className="mt-5 grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-2 2xl:grid-cols-4">
            {AGENTS.map((a) => (
              <li
                key={a}
                className={cn(
                  "relative rounded-lg border px-3 py-2 text-[12px] transition-all duration-500",
                  completed.has(a) && "border-blue/60 bg-blue/[0.1] text-fg",
                  running.has(a) && "border-blue text-fg shadow-[0_0_24px_-6px_rgba(0,186,242,0.8)]",
                  !completed.has(a) && !running.has(a) && (routed.has(a) ? "border-line-strong text-fg-muted" : "border-line text-fg-faint/60"),
                )}
              >
                {ta(a)}
                {running.has(a) && <motion.span className="absolute right-2 top-2.5 size-1.5 rounded-full bg-blue" animate={{ opacity: [0.2, 1, 0.2] }} transition={{ duration: 0.9, repeat: Infinity }} />}
              </li>
            ))}
          </ul>
          <ol className="mt-6 space-y-3 border-l border-line pl-5">
            <AnimatePresence initial={false}>
              {turn.nodes
                .filter((n) => n.status === "completed")
                .map((n, i) => (
                  <motion.li key={`${n.node}-${i}`} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} className="relative">
                    <span className="absolute -left-[23.5px] top-1.5 size-2 rounded-full bg-blue" />
                    <p className="flex items-baseline justify-between gap-3 text-[12px]">
                      <span className="font-medium text-fg">{ta(n.node)}</span>
                      {n.latency_ms != null && <span className="num font-mono text-[10px] text-fg-faint">{n.latency_ms} ms</span>}
                    </p>
                    <p className="text-[12px] leading-relaxed text-fg-muted">{n.summary}</p>
                  </motion.li>
                ))}
            </AnimatePresence>
          </ol>
          {showAudit && audit && (
            <div className="mt-6 overflow-x-auto rounded-xl border border-line">
              <table className="w-full text-[11px]">
                <thead className="text-left text-fg-faint">
                  <tr className="border-b border-line">
                    <th className="px-3 py-2 font-normal">Node</th>
                    <th className="px-3 py-2 font-normal">Event</th>
                    <th className="px-3 py-2 font-normal">Model</th>
                    <th className="px-3 py-2 text-right font-normal">ms</th>
                    <th className="px-3 py-2 text-right font-normal">Tokens</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {audit.map((r, i) => (
                    <tr key={i} className="num font-mono text-fg-muted">
                      <td className="px-3 py-1.5 text-fg">{r.node}</td>
                      <td className="px-3 py-1.5">{r.event}</td>
                      <td className="px-3 py-1.5">{r.model ?? "—"}</td>
                      <td className="px-3 py-1.5 text-right">{r.latency_ms ?? "—"}</td>
                      <td className="px-3 py-1.5 text-right">{r.tokens_in != null ? `${r.tokens_in}/${r.tokens_out ?? 0}` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

function History({ items }: { items: RunSummary[] }) {
  const t = useTranslations("planner");
  return (
    <section className="bg-ink-950 px-5 py-8 md:px-8">
      <h2 className="text-[12px] uppercase tracking-[0.16em] text-fg-faint">{t("history")}</h2>
      {items.length === 0 ? (
        <p className="mt-4 text-[13px] text-fg-faint">{t("noHistory")}</p>
      ) : (
        <ul className="mt-3 divide-y divide-line">
          {items.slice(0, 8).map((r) => (
            <li key={r.id} className="py-2.5">
              <p className="truncate text-[13px] text-fg-muted">{r.query}</p>
              <p className="num font-mono text-[10px] text-fg-faint">
                {r.intent ?? "—"} · {r.status} · {new Date(r.created_at).toLocaleString()}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
