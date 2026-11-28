import { useState } from "react";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ErrorBanner } from "../components/common/States";
import { useAuth } from "../hooks/useAuth";
import { updateShop } from "../services/api";
import { categories } from "../utils/validation";

export function SettingsPage() {
  const { user, shop, setShop, logout } = useAuth();
  const [name, setName] = useState(shop?.name ?? "");
  const [owner, setOwner] = useState(shop?.owner_name ?? "");
  const [phone, setPhone] = useState(shop?.phone ?? "");
  const [category, setCategory] = useState(shop?.category ?? "Grocery");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <h1 className="text-2xl font-extrabold">Settings</h1>
      <p className="text-sm text-muted">Signed in as {user?.email}. Currency stays PKR, and money is stored in paisa.</p>
      <form className="space-y-3 rounded-2xl border border-sea-pale bg-white p-5 shadow-soft" onSubmit={async (event) => {
        event.preventDefault();
        setError(null);
        try {
          const updated = await updateShop({ name, owner_name: owner, phone, category });
          setShop(updated);
          setMessage("Shop profile saved.");
        } catch (err) {
          setMessage(null);
          setError(err instanceof Error ? err.message : "Could not save.");
        }
      }}>
        <label className="block text-sm font-semibold">Shop name<Input value={name} onChange={(event) => setName(event.target.value)} /></label>
        <label className="block text-sm font-semibold">Owner<Input value={owner} onChange={(event) => setOwner(event.target.value)} /></label>
        <label className="block text-sm font-semibold">Phone<Input value={phone} onChange={(event) => setPhone(event.target.value)} /></label>
        <label className="block text-sm font-semibold">Category
          <select className="mt-1 h-11 w-full rounded-xl border border-sea-soft px-3" value={category} onChange={(event) => setCategory(event.target.value)}>
            {categories.map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
        <ErrorBanner message={error} />
        {message ? <p className="text-sm text-sea-deep">{message}</p> : null}
        <Button type="submit">Save profile</Button>
      </form>
      <Button variant="secondary" onClick={logout}>Log out</Button>
    </div>
  );
}
