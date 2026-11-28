import { useEffect, useState } from "react";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Dialog } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import { ErrorBanner } from "../components/common/States";
import { createTransaction, deleteTransaction, getCustomers, getDashboard, getProducts, getTransactions, updateTransaction } from "../services/api";
import type { Customer, Product, Transaction, TransactionInput } from "../types";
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
                <td className="px-3">{row.description}{row.customer_name ? ` · ${row.customer_name}` : ""}</td>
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
      <p className="text-xs text-muted">{row.occurred_on}{row.customer_name ? ` · ${row.customer_name}` : ""}</p>
      <div className="mt-3 flex gap-3 text-sm font-semibold"><button onClick={onEdit}>Edit</button><button className="text-clay" onClick={onDelete}>Delete</button></div>
    </div>
  );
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
  const [productId, setProductId] = useState<number | "">(initial?.items[0]?.product_id ?? "");
  const [qty, setQty] = useState(initial?.items[0] ? millisToInput(initial.items[0].quantity_millis) : "1");
  const [total, setTotal] = useState(initial?.items[0] ? paisaToInput(initial.items[0].line_total_paisa) : "");
  const [error, setError] = useState<string | null>(null);
  const itemized = type === "sale" || type === "purchase" || (type === "credit" && productId !== "");

  return (
    <form className="space-y-3" onSubmit={async (event) => {
      event.preventDefault();
      setError(null);
      try {
        const product = products.find((item) => item.id === Number(productId));
        const quantity = qtyToMillis(qty);
        const line = rupeesToPaisa(total);
        const money = rupeesToPaisa(amount);
        const payload: TransactionInput = {
          type,
          occurred_on: date,
          description,
          customer_id: customerId === "" ? null : Number(customerId),
          items: itemized && product && quantity && line ? [{
            product_id: product.id,
            product_name: product.name,
            unit: product.unit,
            quantity_millis: quantity,
            line_total_paisa: line,
          }] : [],
          amount_paisa: itemized ? undefined : money ?? undefined,
        };
        await onSubmit(payload);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not save.");
      }
    }}>
      <div className="grid gap-3 sm:grid-cols-2">
        <select className="h-11 rounded-xl border border-sea-soft px-3" value={type} onChange={(event) => setType(event.target.value)}>
          {types.filter(Boolean).map((item) => <option key={item}>{item}</option>)}
        </select>
        <Input type="date" value={date} onChange={(event) => setDate(event.target.value)} required />
      </div>
      <select className="h-11 w-full rounded-xl border border-sea-soft px-3" value={customerId} onChange={(event) => setCustomerId(event.target.value ? Number(event.target.value) : "")}>
        <option value="">No customer</option>
        {customers.map((customer) => <option key={customer.id} value={customer.id}>{customer.name}</option>)}
      </select>
      <Input placeholder="Description" value={description} onChange={(event) => setDescription(event.target.value)} />
      {type !== "expense" && type !== "repayment" ? (
        <div className="grid gap-2 sm:grid-cols-3">
          <select className="h-11 rounded-xl border border-sea-soft px-3" value={productId} onChange={(event) => setProductId(event.target.value ? Number(event.target.value) : "")}>
            <option value="">Product</option>
            {products.map((product) => <option key={product.id} value={product.id}>{product.name} ({formatQty(product.stock_millis)})</option>)}
          </select>
          <Input aria-label="Quantity" value={qty} onChange={(event) => setQty(event.target.value)} />
          <Input aria-label="Line total" placeholder="Line total Rs" value={total} onChange={(event) => setTotal(event.target.value)} />
        </div>
      ) : null}
      {!itemized ? <Input aria-label="Amount" placeholder="Amount Rs" value={amount} onChange={(event) => setAmount(event.target.value)} /> : null}
      <ErrorBanner message={error} />
      <Button type="submit">Save transaction</Button>
    </form>
  );
}
