import { useEffect, useState } from "react";
import { Button } from "../components/ui/button";
import { Dialog } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import { ProductForm, type ProductPayload } from "../components/inventory/ProductForm";
import { ErrorBanner } from "../components/common/States";
import { createProduct, deleteProduct, getMovements, getProducts, updateProduct } from "../services/api";
import type { Movement, Product } from "../types";
import { formatMoney, formatQty } from "../utils/money";

export function InventoryPage() {
  const [rows, setRows] = useState<Product[]>([]);
  const [query, setQuery] = useState("");
  const [lowOnly, setLowOnly] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);
  const [movements, setMovements] = useState<Movement[] | null>(null);
  const [selected, setSelected] = useState<Product | null>(null);

  async function load() {
    const result = await getProducts(query, lowOnly);
    setRows(result.items);
  }

  useEffect(() => {
    load().catch((err: Error) => setError(err.message));
  }, [lowOnly]);

  async function save(values: ProductPayload) {
    if (editing) await updateProduct(editing.id, values);
    else await createProduct(values);
    setOpen(false);
    setEditing(null);
    await load();
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">Inventory</h1>
          <p className="text-sm text-muted">Confirmed sales reduce stock. Purchases increase it. Deleting a transaction reverses the change.</p>
        </div>
        <Button onClick={() => { setEditing(null); setOpen(true); }}>Add product</Button>
      </div>
      <div className="flex flex-wrap gap-2">
        <Input className="max-w-xs" placeholder="Search products" value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void load(); }} />
        <Button variant={lowOnly ? "default" : "secondary"} onClick={() => setLowOnly((value) => !value)}>Low stock</Button>
      </div>
      <ErrorBanner message={error} />
      {rows.some((row) => row.low_stock) ? <p className="rounded-xl bg-gold/15 px-3 py-2 text-sm">Some products are at or below their alert level. Open one to restock.</p> : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {rows.map((row) => (
          <article key={row.id} className="rounded-2xl border border-sea-pale bg-white p-4 shadow-soft">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2 className="font-bold">{row.name}</h2>
                <p className="text-xs text-muted">{row.category} · {row.unit}</p>
              </div>
              {row.low_stock ? <span className="rounded-full bg-gold/20 px-2 py-1 text-xs font-bold">Low</span> : null}
            </div>
            <p className="mt-3 text-2xl font-extrabold">{formatQty(row.stock_millis)} <span className="text-sm font-semibold text-muted">{row.unit}</span></p>
            <p className="mt-1 text-xs text-muted">Buy {formatMoney(row.purchase_price_paisa)} · Sell {formatMoney(row.selling_price_paisa)}</p>
            <div className="mt-3 flex flex-wrap gap-2 text-sm font-semibold">
              <button onClick={() => { setEditing(row); setOpen(true); }}>Edit</button>
              <button onClick={async () => { setSelected(row); setMovements((await getMovements(row.id)).items); }}>History</button>
              <button className="text-clay" onClick={async () => {
                try {
                  await deleteProduct(row.id);
                  await load();
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not delete.");
                }
              }}>Delete</button>
            </div>
          </article>
        ))}
      </div>
      {!rows.length ? <p className="text-sm text-muted">No products yet. Add cheeni, oil, or bread before the demo sale.</p> : null}
      <Dialog open={open} onOpenChange={setOpen} title={editing ? "Edit product" : "Add product"}>
        <ProductForm
          key={editing?.id ?? "new"}
          initial={editing ?? undefined}
          submitLabel={editing ? "Save changes" : "Add product"}
          onSubmit={save}
        />
      </Dialog>
      <Dialog open={Boolean(selected)} onOpenChange={(next) => { if (!next) setSelected(null); }} title={selected ? `${selected.name} stock history` : "History"}>
        <div className="space-y-2 text-sm">
          {movements?.map((movement) => (
            <div key={movement.id} className="flex justify-between border-b border-sea-pale py-2">
              <span className="capitalize">{movement.reason}{movement.effective ? "" : " · reversed"}</span>
              <span className="font-semibold">{formatQty(movement.delta_millis)}</span>
            </div>
          ))}
          {!movements?.length ? <p className="text-muted">No movements yet.</p> : null}
        </div>
      </Dialog>
    </div>
  );
}
