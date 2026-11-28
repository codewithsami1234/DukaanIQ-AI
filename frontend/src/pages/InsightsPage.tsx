import { useState } from "react";
import { Button } from "../components/ui/button";
import { Textarea } from "../components/ui/textarea";
import { ErrorBanner } from "../components/common/States";
import { askInsight } from "../services/api";
import type { Insight } from "../types";
import { formatMoney } from "../utils/money";

const questions = [
  "Which product sold the most this week?",
  "How much did I earn today?",
  "Which products need restocking?",
  "How much credit is outstanding?",
  "What were my highest expenses?",
  "Compare this month with last month.",
];

export function InsightsPage() {
  const [question, setQuestion] = useState(questions[0]);
  const [result, setResult] = useState<Insight | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function ask(value = question) {
    setBusy(true);
    setError(null);
    try {
      setResult(await askInsight(value));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not answer.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div>
        <h1 className="text-2xl font-extrabold">Business insights</h1>
        <p className="text-sm text-muted">Answers are calculated from your records. If the records do not contain an answer, the page says so.</p>
      </div>
      <div className="flex flex-wrap gap-2">
        {questions.map((item) => (
          <button key={item} className="rounded-full bg-sea-pale px-3 py-1.5 text-left text-xs font-semibold text-sea-deep" type="button" onClick={() => { setQuestion(item); void ask(item); }}>{item}</button>
        ))}
      </div>
      <form onSubmit={(event) => { event.preventDefault(); void ask(); }}>
        <Textarea value={question} onChange={(event) => setQuestion(event.target.value)} />
        <Button className="mt-3" type="submit" disabled={busy}>{busy ? "Checking records…" : "Ask"}</Button>
      </form>
      <ErrorBanner message={error} />
      {result ? (
        <article className="space-y-4 rounded-2xl border border-sea-pale bg-white p-5 shadow-soft">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">{result.data_available ? "From your records" : "No matching records"}</p>
          <p className="text-lg font-semibold leading-relaxed">{result.answer}</p>
          {result.period_start ? <p className="text-xs text-muted">{result.period_start}{result.period_end ? ` to ${result.period_end}` : ""}</p> : null}
          <div className="grid gap-2 sm:grid-cols-2">
            {result.facts.map((fact) => (
              <div key={fact.label} className="rounded-xl bg-cream px-3 py-2">
                <p className="text-xs text-muted">{fact.label}</p>
                <p className="font-bold">{fact.paisa != null ? formatMoney(fact.paisa) : fact.text}</p>
              </div>
            ))}
          </div>
          {result.rows.map((row) => (
            <div key={`${row.name}-${row.detail}`} className="flex items-center justify-between gap-3 border-t border-sea-pale py-2 text-sm">
              <span>{row.name}<span className="block text-xs text-muted">{row.detail}</span></span>
              {row.paisa != null ? <span className="font-semibold">{formatMoney(row.paisa)}</span> : null}
            </div>
          ))}
        </article>
      ) : null}
    </div>
  );
}
