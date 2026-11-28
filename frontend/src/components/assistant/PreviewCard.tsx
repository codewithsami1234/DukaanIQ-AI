import { useState } from "react";
import type { Customer, Draft, Product, TransactionInput } from "../../types";
import { formatMoney, millisToInput, paisaToInput, qtyToMillis, rupeesToPaisa, unitPricePaisa } from "../../utils/money";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Card } from "../ui/card";

type EditableItem = {
  product_id: number | null;
  product_name: string;
  unit: string;
  matched: boolean;
  qty: string;
  total: string;
};

export function PreviewCard({
  draft,
  products,
  customers,
  suggestionId,
  currency = "PKR",
  onConfirm,
  onDiscard,
  onCreateProduct,
  onCreateCustomer,
}: {
  draft: Draft;
  products: Product[];
  customers: Customer[];
  suggestionId?: number | null;
  currency?: string;
  onConfirm: (payload: TransactionInput) => Promise<void> | void;
  onDiscard: () => void;
  onCreateProduct?: (body: Omit<Product, "id" | "low_stock" | "created_at">) => Promise<Product>;
  onCreateCustomer?: (name: string) => Promise<Customer>;
}) {
  const [type, setType] = useState(draft.type ?? "sale");
  const [date, setDate] = useState(draft.occurred_on ?? "");
  const [description, setDescription] = useState(draft.description ?? "");
  const [customerId, setCustomerId] = useState<number | "">(draft.customer_id ?? "");
  const [amount, setAmount] = useState(draft.amount_paisa != null ? paisaToInput(draft.amount_paisa) : "");
  const [items, setItems] = useState<EditableItem[]>(
    draft.items.map((item) => ({
      product_id: item.product_id,
      product_name: item.product_name,
      unit: item.unit,
      matched: item.matched,
      qty: millisToInput(item.quantity_millis),
      total: paisaToInput(item.line_total_paisa),
    })),
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState<number | null>(null);
  const [stock, setStock] = useState("");
  const [cost, setCost] = useState("");
  const [sell, setSell] = useState("");

  if (!draft.recognized || draft.needs_clarification) {
    return (
      <Card className="p-4 text-sm text-forest">
        <p>{draft.clarification}</p>
      </Card>
    );
  }

  const needsItems = items.length > 0 && type !== "expense" && type !== "repayment";
  const missingProduct = needsItems && items.some((item) => !item.product_id);
  const needsCustomer = type === "credit" || type === "repayment";

  async function confirm() {
    setError(null);
    const parsedItems = items.map((item) => {
      const quantity = qtyToMillis(item.qty);
      const lineTotal = rupeesToPaisa(item.total);
      return { item, quantity, lineTotal };
    });
    if (needsItems && parsedItems.some((row) => row.quantity == null || row.quantity <= 0 || row.lineTotal == null || row.lineTotal <= 0)) {
      setError("Check quantity and line total. Use numbers only.");
      return;
    }
    const amountPaisa = rupeesToPaisa(amount);
    if (!needsItems && (amountPaisa == null || amountPaisa <= 0)) {
      setError("Enter the amount in rupees.");
      return;
    }
    setBusy(true);
    try {
      await onConfirm({
        type,
        occurred_on: date,
        description,
        customer_id: customerId === "" ? null : Number(customerId),
        items: needsItems
          ? parsedItems.map((row) => ({
              product_id: row.item.product_id,
              product_name: row.item.product_name,
              unit: row.item.unit,
              quantity_millis: row.quantity ?? 0,
              line_total_paisa: row.lineTotal ?? 0,
            }))
          : [],
        amount_paisa: needsItems ? undefined : amountPaisa ?? undefined,
        suggestion_id: suggestionId,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-4 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-bold text-forest">Review before saving</h3>
        <span className="text-xs text-muted">Nothing is stored until you confirm.</span>
      </div>
      {draft.notes.map((note) => (
        <p key={note} className="rounded-xl bg-gold/15 px-3 py-2 text-sm text-forest">{note}</p>
      ))}
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="space-y-1 text-sm font-semibold">
          Type
          <select className="h-11 w-full rounded-xl border border-sea-soft px-3 font-medium" value={type} onChange={(event) => setType(event.target.value)}>
            {["sale", "purchase", "expense", "credit", "repayment"].map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm font-semibold">
          Date
          <Input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
        </label>
        <label className="space-y-1 text-sm font-semibold">
          Customer
          <select className="h-11 w-full rounded-xl border border-sea-soft px-3 font-medium" value={customerId} onChange={(event) => setCustomerId(event.target.value ? Number(event.target.value) : "")}>
            <option value="">Walk-in / none</option>
            {customers.map((customer) => (
              <option key={customer.id} value={customer.id}>{customer.name}</option>
            ))}
          </select>
        </label>
      </div>
      {draft.customer_name && customerId === "" && onCreateCustomer ? (
        <Button type="button" variant="secondary" onClick={async () => {
          const created = await onCreateCustomer(draft.customer_name || "");
          setCustomerId(created.id);
        }}>
          Save customer {draft.customer_name}
        </Button>
      ) : null}
      <label className="block space-y-1 text-sm font-semibold">
        Description
        <Input value={description} onChange={(event) => setDescription(event.target.value)} />
      </label>
      {needsItems ? items.map((item, index) => (
        <div key={`${item.product_name}-${index}`} className="grid gap-3 rounded-xl bg-cream p-3 sm:grid-cols-4">
          <label className="space-y-1 text-xs font-semibold sm:col-span-2">
            Product
            <select
              className="h-11 w-full rounded-xl border border-sea-soft bg-white px-3 text-sm"
              value={item.product_id ?? ""}
              onChange={(event) => {
                const product = products.find((row) => row.id === Number(event.target.value));
                setItems((current) => current.map((row, rowIndex) => rowIndex === index ? {
                  ...row,
                  product_id: product?.id ?? null,
                  product_name: product?.name ?? row.product_name,
                  unit: product?.unit ?? row.unit,
                  matched: Boolean(product),
                } : row));
              }}
            >
              <option value="">{item.product_name} — choose saved product</option>
              {products.map((product) => (
                <option key={product.id} value={product.id}>{product.name}</option>
              ))}
            </select>
          </label>
          <label className="space-y-1 text-xs font-semibold" htmlFor={`qty-${index}`}>
            Quantity
            <Input
              id={`qty-${index}`}
              aria-label={index === 0 ? "Quantity" : `Quantity ${index + 1}`}
              value={item.qty}
              onChange={(event) => setItems((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, qty: event.target.value } : row))}
            />
          </label>
          <label className="space-y-1 text-xs font-semibold">
            Line total (Rs)
            <Input
              aria-label={index === 0 ? "Line total" : `Line total ${index + 1}`}
              value={item.total}
              onChange={(event) => setItems((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, total: event.target.value } : row))}
            />
          </label>
          <p className="text-xs text-muted sm:col-span-4">
            Unit price from this total: {formatMoney(unitPricePaisa(rupeesToPaisa(item.total) ?? 0, qtyToMillis(item.qty) ?? 0), currency)} / {item.unit}
          </p>
          {!item.product_id && onCreateProduct ? (
            <div className="sm:col-span-4">
              {adding === index ? (
                <div className="grid gap-2 sm:grid-cols-4">
                  <Input placeholder="Stock on hand" value={stock} onChange={(event) => setStock(event.target.value)} />
                  <Input placeholder="Purchase price" value={cost} onChange={(event) => setCost(event.target.value)} />
                  <Input placeholder="Selling price" value={sell} onChange={(event) => setSell(event.target.value)} />
                  <Button type="button" variant="secondary" onClick={async () => {
                    const stockMillis = qtyToMillis(stock);
                    const purchase = rupeesToPaisa(cost);
                    const selling = rupeesToPaisa(sell);
                    if (stockMillis == null || purchase == null || selling == null) {
                      setError("Enter stock, purchase price, and selling price for the new product.");
                      return;
                    }
                    const created = await onCreateProduct({
                      name: item.product_name,
                      category: "General",
                      unit: item.unit,
                      stock_millis: stockMillis,
                      purchase_price_paisa: purchase,
                      selling_price_paisa: selling,
                      low_stock_millis: 1000,
                    });
                    setItems((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, product_id: created.id, matched: true, unit: created.unit } : row));
                    setAdding(null);
                  }}>Save product</Button>
                </div>
              ) : (
                <Button type="button" variant="secondary" onClick={() => {
                  setAdding(index);
                  setStock(item.qty);
                  setSell(paisaToInput(unitPricePaisa(rupeesToPaisa(item.total) ?? 0, qtyToMillis(item.qty) ?? 0)));
                  setCost("");
                }}>Add {item.product_name} to inventory</Button>
              )}
            </div>
          ) : null}
        </div>
      )) : (
        <label className="block space-y-1 text-sm font-semibold">
          Amount (Rs)
          <Input aria-label="Amount" value={amount} onChange={(event) => setAmount(event.target.value)} />
        </label>
      )}
      {error ? <p role="alert" className="text-sm text-clay">{error}</p> : null}
      <div className="flex flex-wrap gap-2">
        <Button type="button" onClick={confirm} disabled={busy || missingProduct || (needsCustomer && customerId === "") || !date}>
          {busy ? "Saving…" : "Confirm and save"}
        </Button>
        <Button type="button" variant="secondary" onClick={onDiscard}>Discard</Button>
      </div>
    </Card>
  );
}
