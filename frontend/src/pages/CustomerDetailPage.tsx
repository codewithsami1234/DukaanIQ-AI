import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ErrorBanner } from "../components/common/States";
import { getCustomer, getDashboard, postCredit } from "../services/api";
import type { Customer, LedgerEntry, Transaction } from "../types";
import { formatMoney, rupeesToPaisa } from "../utils/money";

export function CustomerDetailPage() {
  const { id } = useParams();
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [ledger, setLedger] = useState<LedgerEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [amount, setAmount] = useState("");
  const [day, setDay] = useState("");
  const [note, setNote] = useState("Repayment");

  async function load() {
    const result = await getCustomer(Number(id));
    setCustomer(result.customer);
    setTransactions(result.transactions);
    setLedger(result.ledger);
  }

  useEffect(() => {
    getDashboard().then((dashboard) => setDay(dashboard.as_of)).catch(() => undefined);
    load().catch((err: Error) => setError(err.message));
  }, [id]);

  if (!customer) return <p className="text-muted">Loading customer…</p>;

  return (
    <div className="space-y-5">
      <Link className="text-sm font-semibold text-sea-deep" to="/customers">Back to customers</Link>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">{customer.name}</h1>
          <p className="text-sm text-muted">{customer.phone || "No phone"}</p>
        </div>
        <p className="text-right"><span className="block text-xs text-muted">Outstanding</span><span className="text-2xl font-extrabold">{formatMoney(customer.outstanding_paisa)}</span></p>
      </div>
      <form className="grid gap-2 rounded-2xl border border-sea-pale bg-white p-4 shadow-soft md:grid-cols-4" onSubmit={async (event) => {
        event.preventDefault();
        const paisa = rupeesToPaisa(amount);
        if (!paisa || !day) {
          setError("Enter a repayment amount and date.");
          return;
        }
        try {
          await postCredit({ customer_id: customer.id, direction: "repayment", amount_paisa: paisa, occurred_on: day, note });
          setAmount("");
          await load();
        } catch (err) {
          setError(err instanceof Error ? err.message : "Could not record the repayment.");
        }
      }}>
        <Input aria-label="Repayment amount" placeholder="Repayment Rs" value={amount} onChange={(event) => setAmount(event.target.value)} />
        <Input type="date" value={day} onChange={(event) => setDay(event.target.value)} />
        <Input value={note} onChange={(event) => setNote(event.target.value)} />
        <Button type="submit">Record repayment</Button>
      </form>
      <ErrorBanner message={error} />
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-2xl border border-sea-pale bg-white p-4 shadow-soft">
          <h2 className="mb-3 font-bold">Ledger</h2>
          {ledger.map((entry) => (
            <div key={entry.id} className="grid grid-cols-3 gap-2 border-t border-sea-pale py-2 text-sm">
              <span className="capitalize">{entry.direction}</span>
              <span>{formatMoney(entry.amount_paisa)}</span>
              <span className="text-right font-semibold">{formatMoney(entry.balance_paisa)}</span>
            </div>
          ))}
          {!ledger.length ? <p className="text-sm text-muted">No udhaar entries yet.</p> : null}
        </section>
        <section className="rounded-2xl border border-sea-pale bg-white p-4 shadow-soft">
          <h2 className="mb-3 font-bold">History</h2>
          {transactions.map((tx) => (
            <div key={tx.id} className="flex items-center justify-between gap-3 border-t border-sea-pale py-2 text-sm">
              <div><Badge tone={tx.status === "void" ? "void" : tx.type}>{tx.type}</Badge><p>{tx.description}</p><p className="text-xs text-muted">{tx.occurred_on}</p></div>
              <span className="font-semibold">{formatMoney(tx.total_paisa)}</span>
            </div>
          ))}
          {!transactions.length ? <p className="text-sm text-muted">No transactions for this customer.</p> : null}
        </section>
      </div>
    </div>
  );
}
