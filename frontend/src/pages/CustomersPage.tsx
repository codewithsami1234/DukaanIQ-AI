import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CustomerForm } from "../components/customers/CustomerForm";
import { Button } from "../components/ui/button";
import { Dialog } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import { ErrorBanner } from "../components/common/States";
import { ApiError, createCustomer, deleteCustomer, getCustomers, updateCustomer } from "../services/api";
import type { Customer } from "../types";
import { formatMoney } from "../utils/money";
import type { CustomerValues } from "../utils/validation";

export function CustomersPage() {
  const [rows, setRows] = useState<Customer[]>([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Customer | null>(null);
  const [matches, setMatches] = useState<{ id: number; name: string; phone: string }[] | null>(null);
  const [pending, setPending] = useState<CustomerValues | null>(null);

  async function load() {
    setRows((await getCustomers(query)).items);
  }

  useEffect(() => {
    load().catch((err: Error) => setError(err.message));
  }, []);

  async function save(values: CustomerValues, confirm = false) {
    setError(null);
    try {
      const body = { ...values, confirm_duplicate: confirm };
      if (editing) await updateCustomer(editing.id, body);
      else await createCustomer(body);
      setOpen(false);
      setEditing(null);
      setMatches(null);
      setPending(null);
      await load();
    } catch (err) {
      if (err instanceof ApiError && err.matches?.length) {
        setPending(values);
        setMatches(err.matches);
        setError(err.message);
        return;
      }
      setError(err instanceof Error ? err.message : "Could not save the customer.");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">Customers</h1>
          <p className="text-sm text-muted">Outstanding udhaar is credit given minus repayments.</p>
        </div>
        <Button onClick={() => { setEditing(null); setMatches(null); setPending(null); setOpen(true); }}>Add customer</Button>
      </div>
      <Input className="max-w-xs" placeholder="Search" value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void load(); }} />
      <ErrorBanner message={error} />
      <div className="grid gap-3 md:grid-cols-2">
        {rows.map((row) => (
          <article key={row.id} className="rounded-2xl border border-sea-pale bg-white p-4 shadow-soft">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="font-bold">{row.name}</h2>
                <p className="text-sm text-muted">{row.phone || "No phone"} {row.notes ? `· ${row.notes}` : ""}</p>
              </div>
              <p className="text-right text-sm font-bold">{formatMoney(row.outstanding_paisa)}<span className="block text-xs font-medium text-muted">outstanding</span></p>
            </div>
            <div className="mt-3 flex gap-3 text-sm font-semibold">
              <Link to={`/customers/${row.id}`}>Ledger</Link>
              <button onClick={() => { setEditing(row); setOpen(true); }}>Edit</button>
              <button className="text-clay" onClick={async () => {
                try {
                  await deleteCustomer(row.id);
                  await load();
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not delete.");
                }
              }}>Delete</button>
            </div>
          </article>
        ))}
      </div>
      {!rows.length ? <p className="text-sm text-muted">No customers yet.</p> : null}
      <Dialog open={open} onOpenChange={setOpen} title={editing ? "Edit customer" : "Add customer"}>
        <CustomerForm
          key={editing?.id ?? "new"}
          initial={editing ? { name: editing.name, phone: editing.phone, notes: editing.notes } : undefined}
          submitLabel={editing ? "Save customer" : "Add customer"}
          onSubmit={(values) => save(values)}
        />
        {matches && pending ? (
          <div role="alert" className="mt-4 space-y-3 rounded-xl border border-clay/40 bg-clay/5 p-3 text-sm">
            <p>Choose the existing customer, or confirm that this is a different person. Histories are not merged.</p>
            <ul>
              {matches.map((match) => (
                <li key={match.id}>{match.name} · {match.phone || "no phone"}</li>
              ))}
            </ul>
            <div className="flex flex-wrap gap-2">
              <Button type="button" onClick={() => { setOpen(false); setMatches(null); setPending(null); }}>Keep the existing customer</Button>
              {error?.includes("different person") ? (
                <Button type="button" onClick={() => void save(pending, true)}>Save as a different person</Button>
              ) : null}
            </div>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}
