import { useEffect, useState } from "react";
import { PreviewCard } from "../components/assistant/PreviewCard";
import { ErrorBanner } from "../components/common/States";
import { Button } from "../components/ui/button";
import { Textarea } from "../components/ui/textarea";
import { useAuth } from "../hooks/useAuth";
import { createCustomer, createProduct, createTransaction, discardSuggestion, getCustomers, getProducts, parseUtterance } from "../services/api";
import type { Customer, Draft, Product, TransactionInput } from "../types";

const prompts = [
  "Aaj 10 bread 500 rupay ki bechi.",
  "Ali ne 2000 rupay udhaar liye.",
  "Shop ka bijli bill 3500 rupay pay kiya.",
  "20 oil bottles 9000 rupay mein purchase ki.",
];

type Bubble = { role: "user" | "assistant"; content: string; draft?: Draft; suggestionId?: number | null; settled?: boolean };

export function AssistantPage() {
  const { shop } = useAuth();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Bubble[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);

  async function loadLists() {
    const [productPage, customerPage] = await Promise.all([getProducts(), getCustomers()]);
    setProducts(productPage.items);
    setCustomers(customerPage.items);
  }

  useEffect(() => {
    loadLists().catch((err: Error) => setError(err.message));
  }, []);

  async function send(value = text) {
    const trimmed = value.trim();
    if (!trimmed) return;
    setBusy(true);
    setError(null);
    try {
      const result = await parseUtterance(trimmed, conversationId);
      setConversationId(result.conversation_id);
      setMessages((current) => [
        ...current,
        { role: "user", content: trimmed },
        { role: "assistant", content: result.message, draft: result.draft, suggestionId: result.suggestion_id },
      ]);
      setText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The assistant could not read that.");
    } finally {
      setBusy(false);
    }
  }

  async function confirm(index: number, payload: TransactionInput) {
    await createTransaction(payload);
    await loadLists();
    setMessages((current) => current.map((message, messageIndex) => messageIndex === index ? { ...message, settled: true, content: `${message.content} Saved to the ledger.` } : message));
  }

  return (
    <div className="mx-auto flex min-h-[70vh] max-w-3xl flex-col">
      <div className="mb-4">
        <h1 className="text-2xl font-extrabold">AI Assistant</h1>
        <p className="text-sm text-muted">Roman Urdu or English. The preview is editable, and nothing is saved until you confirm.</p>
      </div>
      <div className="mb-4 flex flex-wrap gap-2">
        {prompts.map((prompt) => (
          <button key={prompt} className="rounded-full bg-sea-pale px-3 py-1.5 text-left text-xs font-semibold text-sea-deep" onClick={() => setText(prompt)} type="button">
            {prompt}
          </button>
        ))}
      </div>
      <div className="flex-1 space-y-3">
        {messages.length === 0 ? <p className="rounded-2xl bg-white p-5 text-sm text-muted shadow-soft">Try: “Aaj 5 kilo cheeni 750 rupay ki biki.”</p> : null}
        {messages.map((message, index) => (
          <div key={`${message.role}-${index}`} className={message.role === "user" ? "ml-auto max-w-[90%] rounded-2xl bg-brand px-4 py-3 text-sm text-white" : "max-w-full space-y-3"}>
            {message.role === "assistant" && message.content !== message.draft?.clarification ? (
              <div className="rounded-2xl bg-white px-4 py-3 text-sm shadow-soft">{message.content}</div>
            ) : message.role === "user" ? message.content : null}
            {message.draft && !message.settled ? (
              <PreviewCard
                draft={message.draft}
                products={products}
                customers={customers}
                suggestionId={message.suggestionId}
                currency={shop?.currency}
                onConfirm={(payload) => confirm(index, payload)}
                onDiscard={async () => {
                  if (message.suggestionId) await discardSuggestion(message.suggestionId);
                  setMessages((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, settled: true } : row));
                }}
                onCreateProduct={async (body) => {
                  const created = await createProduct(body);
                  await loadLists();
                  return created;
                }}
                onCreateCustomer={async (name) => {
                  const created = await createCustomer({ name, phone: "" });
                  await loadLists();
                  return created;
                }}
              />
            ) : null}
          </div>
        ))}
        {busy ? <p className="text-sm text-muted">Reading the entry…</p> : null}
        <ErrorBanner message={error} />
      </div>
      <form className="sticky bottom-4 mt-4 rounded-3xl border border-sea-pale bg-white p-3 shadow-soft" onSubmit={(event) => { event.preventDefault(); void send(); }}>
        <Textarea value={text} onChange={(event) => setText(event.target.value)} placeholder="Aaj ki sale Roman Urdu ya English mein likhein" />
        <div className="mt-3 flex justify-end">
          <Button type="submit" disabled={busy || !text.trim()}>{busy ? "Reading…" : "Extract transaction"}</Button>
        </div>
      </form>
    </div>
  );
}
