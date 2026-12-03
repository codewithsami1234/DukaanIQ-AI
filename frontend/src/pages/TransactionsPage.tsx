import { useEffect, useRef, useState, type FormEvent } from "react";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Dialog } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import { ErrorBanner } from "../components/common/States";
import { createTransaction, deleteTransaction, getCustomers, getDashboard, getProducts, getTransactions, updateTransaction } from "../services/api";
import type { Customer, Product, Transaction, TransactionInput, TxItem } from "../types";
import { formatMoney, formatQty, millisToInput, paisaToInput, qtyToMillis, rupeesToPaisa } from "../utils/money";

const types = ["", "sale", "expense", "purchase", "credit", "repayment"];

export function TransactionsPage() {
  const [rows, setRows] = useState<Transaction[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [type, setType] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Transaction | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [day, setDay] = useState("");

  async function load(nextPage = page) {
    const params = new URLSearchParams({ page: String(nextPage), page_size: "8" });
    if (query) params.set("q", query);
    if (type) params.set("type", type);
    if (from) params.set("date_from", from);
    if (to) params.set("date_to", to);
    const result = await getTransactions(params);
    setRows(result.items);
    setTotal(result.total);
    setPage(result.page);
  }

  useEffect(() => {
    Promise.all([getProducts(), getCustomers(), getDashboard()])
      .then(([productPage, customerPage, dashboard]) => {
        setProducts(productPage.items);
        setCustomers(customerPage.items);
        setDay(dashboard.as_of);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    load(1).catch((err: Error) => setError(err.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [type, from, to]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">Transactions</h1>
          <p className="text-sm text-muted">Sales, purchases, expenses, udhaar, and repayments.</p>
        </div>
        <Button onClick={() => { setEditing(null); setOpen(true); }}>New transaction</Button>
      </div>
      <div className="grid gap-2 md:grid-cols-4">
        <Input placeholder="Search" value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void load(1); }} />
        <select className="h-11 rounded-xl border border-sea-soft bg-white px-3 text-sm" value={type} onChange={(event) => setType(event.target.value)}>
          {types.map((item) => <option key={item || "all"} value={item}>{item || "All types"}</option>)}
        </select>
        <Input type="date" value={from} onChange={(event) => setFrom(event.target.value)} />
        <Input type="date" value={to} onChange={(event) => setTo(event.target.value)} />
      </div>
      <ErrorBanner message={error} />
      <div className="space-y-3 md:hidden">
        {rows.map((row) => <TransactionCard key={row.id} row={row} onEdit={() => { setEditing(row); setOpen(true); }} onDelete={() => void remove(row.id)} />)}
      </div>
      <div className="hidden overflow-x-auto rounded-2xl border border-sea-pale bg-white shadow-soft md:block">
        <table className="w-full min-w-[680px] text-left text-sm">
          <thead className="text-xs uppercase text-muted"><tr><th className="px-4 py-3">Date</th><th>Type</th><th>Description</th><th>Total</th><th></th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} className="border-t border-sea-pale">
                <td className="px-4 py-3">{row.occurred_on}</td>
                <td><Badge tone={row.type}>{row.type}</Badge></td>
                <td className="px-3">
                  <div>{row.description}{row.customer_name ? ` · ${row.customer_name}` : ""}</div>
                  <LineList items={row.items} />
                </td>
                <td className="font-semibold">{formatMoney(row.total_paisa)}</td>
                <td className="px-4 py-3 text-right">
                  <button className="mr-3 font-semibold text-sea-deep" onClick={() => { setEditing(row); setOpen(true); }}>Edit</button>
                  <button className="font-semibold text-clay" onClick={() => void remove(row.id)}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!rows.length ? <p className="text-sm text-muted">No transactions match these filters.</p> : null}
      <div className="flex items-center justify-between text-sm">
        <span className="text-muted">{total} records</span>
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => void load(page - 1)}>Previous</Button>
          <Button variant="secondary" size="sm" disabled={page * 8 >= total} onClick={() => void load(page + 1)}>Next</Button>
        </div>
      </div>
      <Dialog open={open} onOpenChange={setOpen} title={editing ? "Edit transaction" : "New transaction"}>
        <TransactionEditor
          key={editing?.id ?? "new"}
          day={day}
          products={products}
          customers={customers}
          initial={editing}
          onSubmit={async (payload) => {
            if (editing) await updateTransaction(editing.id, payload);
            else await createTransaction(payload);
            setOpen(false);
            await load(page);
          }}
        />
      </Dialog>
    </div>
  );

  async function remove(id: number) {
    if (!window.confirm("Delete this transaction and reverse its stock and udhaar effects?")) return;
    try {
      await deleteTransaction(id);
      await load(page);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    }
  }
}

function TransactionCard({ row, onEdit, onDelete }: { row: Transaction; onEdit: () => void; onDelete: () => void }) {
  return (
    <div className="rounded-2xl border border-sea-pale bg-white p-4 shadow-soft">
      <div className="flex items-center justify-between"><Badge tone={row.type}>{row.type}</Badge><span className="font-bold">{formatMoney(row.total_paisa)}</span></div>
      <p className="mt-2 font-semibold">{row.description}</p>
      <LineList items={row.items} />
      <p className="text-xs text-muted">{row.occurred_on}{row.customer_name ? ` · ${row.customer_name}` : ""}</p>
      <div className="mt-3 flex gap-3 text-sm font-semibold"><button onClick={onEdit}>Edit</button><button className="text-clay" onClick={onDelete}>Delete</button></div>
    </div>
  );
}

function LineList({ items }: { items: TxItem[] }) {
  if (!items.length) return null;
  return (
    <ul className="mt-1 space-y-0.5 text-xs text-muted">
      {items.map((item, index) => (
        <li key={item.id ?? `${item.product_id}-${index}`}>
          {item.product_name} {formatQty(item.quantity_millis)} {item.unit} · {formatMoney(item.line_total_paisa)}
        </li>
      ))}
    </ul>
  );
}

type EditorLine = {
  key: string;
  productId: number | "";
  productName: string;
  unit: string;
  qty: string;
  total: string;
};

let lineSequence = 0;

function nextLineKey() {
  lineSequence += 1;
  return `line-${lineSequence}`;
}

function blankLine(): EditorLine {
  return { key: nextLineKey(), productId: "", productName: "", unit: "", qty: "1", total: "" };
}

function linesFrom(initial: Transaction | null): EditorLine[] {
  if (!initial?.items.length) return [blankLine()];
  return initial.items.map((item) => ({
    key: item.id != null ? `item-${item.id}` : nextLineKey(),
    productId: item.product_id ?? "",
    productName: item.product_name,
    unit: item.unit,
    qty: millisToInput(item.quantity_millis),
    total: paisaToInput(item.line_total_paisa),
  }));
}

function TransactionEditor({
  day,
  products,
  customers,
  initial,
  onSubmit,
}: {
  day: string;
  products: Product[];
  customers: Customer[];
  initial: Transaction | null;
  onSubmit: (payload: TransactionInput) => Promise<void>;
}) {
  const [type, setType] = useState(initial?.type ?? "sale");
  const [date, setDate] = useState(initial?.occurred_on ?? day);
  const [customerId, setCustomerId] = useState<number | "">(initial?.customer_id ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [amount, setAmount] = useState(initial && !initial.items.length ? paisaToInput(initial.total_paisa) : "");
  const [lines, setLines] = useState<EditorLine[]>(() => linesFrom(initial));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const savingRef = useRef(false);
  const linesHaveProducts = lines.some((line) => line.productId !== "" || line.total.trim() !== "");
  const showsLines = type === "sale" || type === "purchase" || type === "credit" || linesHaveProducts;
  const creditHasLines = type === "credit" && lines.some((line) => line.productId !== "" || line.total.trim() !== "");
  const itemized = type === "sale" || type === "purchase" || creditHasLines;

  function updateLine(key: string, patch: Partial<EditorLine>) {
    setLines((current) => current.map((line) => (line.key === key ? { ...line, ...patch } : line)));
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (savingRef.current) return;
    setError(null);
    if ((type === "credit" || type === "repayment") && customerId === "") {
      setError("Choose a customer for udhaar or a repayment.");
      return;
    }
    if ((type === "expense" || type === "repayment") && lines.some((line) => line.productId !== "" || line.total.trim() !== "")) {
      setError("Remove the product lines before saving this as an expense or repayment.");
      return;
    }

    let items: NonNullable<TransactionInput["items"]> = [];
    if (itemized) {
      if (!lines.length) {
        setError("Add at least one product line.");
        return;
      }
      const parsed: NonNullable<TransactionInput["items"]> = [];
      for (const line of lines) {
        if (line.productId === "") {
          setError("Select a saved product for this line before confirming.");
          return;
        }
        const quantity = qtyToMillis(line.qty);
        const lineTotal = rupeesToPaisa(line.total);
        if (quantity == null || quantity <= 0 || lineTotal == null || lineTotal <= 0) {
          setError("Check quantity and line total. Use numbers only.");
          return;
        }
        const product = products.find((item) => item.id === Number(line.productId));
        parsed.push({
          product_id: Number(line.productId),
          product_name: product?.name ?? line.productName,
          unit: product?.unit ?? line.unit,
          quantity_millis: quantity,
          line_total_paisa: lineTotal,
        });
      }
      items = parsed;
    }

    let amountPaisa: number | undefined;
    if (!itemized) {
      const money = rupeesToPaisa(amount);
      if (money == null || money <= 0) {
        setError("Enter the amount in rupees.");
        return;
      }
      amountPaisa = money;
    }

    const payload: TransactionInput = {
      type,
      occurred_on: date,
      description,
      customer_id: customerId === "" ? null : Number(customerId),
      items,
      amount_paisa: amountPaisa,
    };

    savingRef.current = true;
    setSaving(true);
    try {
      await onSubmit(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  }

  return (
    <form className="space-y-3" onSubmit={(event) => save(event)}>
      <div className="grid gap-3 sm:grid-cols-2">
        <select className="h-11 rounded-xl border border-sea-soft px-3" aria-label="Type" value={type} onChange={(event) => setType(event.target.value)}>
          {types.filter(Boolean).map((item) => <option key={item}>{item}</option>)}
        </select>
        <Input type="date" value={date} onChange={(event) => setDate(event.target.value)} required />
      </div>
      <select className="h-11 w-full rounded-xl border border-sea-soft px-3" aria-label="Customer" value={customerId} onChange={(event) => setCustomerId(event.target.value ? Number(event.target.value) : "")}>
        <option value="">No customer</option>
        {customers.map((customer) => <option key={customer.id} value={customer.id}>{customer.name}</option>)}
      </select>
      <Input aria-label="Description" placeholder="Description" value={description} onChange={(event) => setDescription(event.target.value)} />
      {showsLines ? (
        <div className="space-y-2">
          {lines.map((line, index) => (
            <div key={line.key} className="space-y-2 rounded-xl border border-sea-pale bg-cream p-3">
              <div className="grid gap-2 sm:grid-cols-2">
                <select
                  className="h-11 rounded-xl border border-sea-soft bg-white px-3 sm:col-span-2"
                  aria-label={`Product ${index + 1}`}
                  value={line.productId}
                  onChange={(event) => {
                    const product = products.find((item) => item.id === Number(event.target.value));
                    updateLine(line.key, {
                      productId: event.target.value ? Number(event.target.value) : "",
                      productName: product?.name ?? "",
                      unit: product?.unit ?? "",
                    });
                  }}
                >
                  <option value="">{line.productId === "" ? line.productName || "Product" : "Product"}</option>
                  {line.productId !== "" && !products.some((product) => product.id === line.productId) ? (
                    <option value={line.productId}>{line.productName}</option>
                  ) : null}
                  {products.map((product) => (
                    <option key={product.id} value={product.id}>{product.name} ({formatQty(product.stock_millis)})</option>
                  ))}
                </select>
                <Input aria-label={`Quantity ${index + 1}`} value={line.qty} onChange={(event) => updateLine(line.key, { qty: event.target.value })} />
                <Input aria-label={`Line total ${index + 1}`} placeholder="Line total Rs" value={line.total} onChange={(event) => updateLine(line.key, { total: event.target.value })} />
              </div>
              <button type="button" className="text-sm font-semibold text-clay" onClick={() => setLines((current) => current.filter((row) => row.key !== line.key))}>
                Remove line {index + 1}
              </button>
            </div>
          ))}
          <Button type="button" variant="secondary" onClick={() => setLines((current) => [...current, blankLine()])}>Add line</Button>
        </div>
      ) : null}
      {!itemized ? <Input aria-label="Amount" placeholder="Amount Rs" value={amount} onChange={(event) => setAmount(event.target.value)} /> : null}
      <ErrorBanner message={error} />
      <Button type="submit" disabled={saving}>{saving ? "Saving…" : "Save transaction"}</Button>
    </form>
  );
}
