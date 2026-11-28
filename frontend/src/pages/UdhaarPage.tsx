import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ErrorBanner } from "../components/common/States";
import { getCustomers, getDashboard, postCredit } from "../services/api";
import type { Customer } from "../types";
import { formatMoney, rupeesToPaisa } from "../utils/money";

export function UdhaarPage() {
  const [rows, setRows] = useState<Customer[]>([]);
  const [customerId, setCustomerId] = useState<number | "">("");
  const [direction, setDirection] = useState<"given" | "repayment">("given");
  const [amount, setAmount] = useState("");
  const [day, setDay] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setRows((await getCustomers()).items);
  }

  useEffect(() => {
    Promise.all([load(), getDashboard().then((dashboard) => setDay(dashboard.as_of))]).catch((err: Error) => setError(err.message));
  }, []);

  const outstanding = rows.reduce((sum, row) => sum + row.outstanding_paisa, 0);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-extrabold">Udhaar ledger</h1>
        <p className="text-sm text-muted">Outstanding balance = total credit given − total repayments. Partial payments are supported.</p>
      </div>
      <p className="rounded-2xl bg-brand px-5 py-4 text-white"><span className="block text-sm text-sea-soft">Total outstanding</span><span className="text-3xl font-extrabold">{formatMoney(outstanding)}</span></p>
      <form className="grid gap-2 rounded-2xl border border-sea-pale bg-white p-4 shadow-soft md:grid-cols-5" onSubmit={async (event) => {
        event.preventDefault();
        const paisa = rupeesToPaisa(amount);
        if (!customerId || !paisa || !day) {
          setError("Choose a customer, amount, and date.");
          return;
        }
        try {
          await postCredit({ customer_id: Number(customerId), direction, amount_paisa: paisa, occurred_on: day, note });
          setAmount("");
          setNote("");
          await load();
        } catch (err) {
          setError(err instanceof Error ? err.message : "Could not record udhaar.");
        }
      }}>
        <select className="h-11 rounded-xl border border-sea-soft px-3" value={customerId} onChange={(event) => setCustomerId(event.target.value ? Number(event.target.value) : "")}>
          <option value="">Customer</option>
          {rows.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
        </select>
        <select className="h-11 rounded-xl border border-sea-soft px-3" value={direction} onChange={(event) => setDirection(event.target.value as "given" | "repayment")}>
          <option value="given">Udhaar given</option>
          <option value="repayment">Repayment</option>
        </select>
        <Input aria-label="Amount" placeholder="Amount Rs" value={amount} onChange={(event) => setAmount(event.target.value)} />
        <Input type="date" value={day} onChange={(event) => setDay(event.target.value)} />
        <Button type="submit">Save</Button>
        <Input className="md:col-span-5" placeholder="Note" value={note} onChange={(event) => setNote(event.target.value)} />
      </form>
      <ErrorBanner message={error} />
      <div className="overflow-x-auto rounded-2xl border border-sea-pale bg-white shadow-soft">
        <table className="w-full min-w-[520px] text-left text-sm">
          <thead className="text-xs uppercase text-muted"><tr><th className="px-4 py-3">Customer</th><th>Phone</th><th>Outstanding</th><th></th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} className="border-t border-sea-pale">
                <td className="px-4 py-3 font-semibold">{row.name}</td>
                <td>{row.phone || "—"}</td>
                <td>{formatMoney(row.outstanding_paisa)}</td>
                <td className="px-4"><Link className="font-semibold text-sea-deep" to={`/customers/${row.id}`}>Open ledger</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
