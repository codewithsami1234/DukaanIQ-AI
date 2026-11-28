import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { ErrorBanner, Field } from "../common/States";
import { categories, loginSchema, registerSchema, type LoginValues, type RegisterValues } from "../../utils/validation";

export function LoginForm({
  onSubmit,
  serverError,
  notice,
}: {
  onSubmit: (values: LoginValues) => Promise<void>;
  serverError?: string | null;
  notice?: string | null;
}) {
  const form = useForm<LoginValues>({ resolver: zodResolver(loginSchema), defaultValues: { email: "", password: "" } });
  return (
    <form data-testid="login-form" className="space-y-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
      {notice ? (
        <div role="status" className="rounded-xl border border-sea-soft bg-sea-pale px-3 py-2 text-sm text-forest">
          {notice}
        </div>
      ) : null}
      <ErrorBanner message={serverError} />
      <Field label="Email" error={form.formState.errors.email?.message}>
        <Input type="email" autoComplete="email" {...form.register("email")} />
      </Field>
      <Field label="Password" error={form.formState.errors.password?.message}>
        <Input type="password" autoComplete="current-password" {...form.register("password")} />
      </Field>
      <Button className="w-full" type="submit" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Signing in…" : "Sign in"}
      </Button>
      <p className="text-center text-sm text-muted">
        New shop? <Link className="font-semibold text-sea-deep" to="/register">Create an account</Link>
      </p>
    </form>
  );
}

export function RegisterForm({
  onSubmit,
  serverError,
}: {
  onSubmit: (values: RegisterValues) => Promise<void>;
  serverError?: string | null;
}) {
  const form = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { email: "", password: "", shop_name: "", owner_name: "", phone: "", category: "Grocery" },
  });
  return (
    <form data-testid="register-form" className="space-y-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
      <ErrorBanner message={serverError} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Shop name" error={form.formState.errors.shop_name?.message}>
          <Input {...form.register("shop_name")} />
        </Field>
        <Field label="Owner name" error={form.formState.errors.owner_name?.message}>
          <Input {...form.register("owner_name")} />
        </Field>
        <Field label="Email" error={form.formState.errors.email?.message}>
          <Input type="email" autoComplete="email" {...form.register("email")} />
        </Field>
        <Field label="Phone" error={form.formState.errors.phone?.message}>
          <Input placeholder="03001234567" {...form.register("phone")} />
        </Field>
        <Field label="Password" error={form.formState.errors.password?.message}>
          <Input type="password" autoComplete="new-password" {...form.register("password")} />
        </Field>
        <Field label="Category" error={form.formState.errors.category?.message}>
          <select className="h-11 w-full rounded-xl border border-sea-soft bg-white px-3 text-sm" {...form.register("category")}>
            {categories.map((category) => (
              <option key={category}>{category}</option>
            ))}
          </select>
        </Field>
      </div>
      <p className="text-xs text-muted">Amounts are stored in paisa. The shop currency is PKR.</p>
      <Button className="w-full" type="submit" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Creating shop…" : "Create shop"}
      </Button>
      <p className="text-center text-sm text-muted">
        Already registered? <Link className="font-semibold text-sea-deep" to="/login">Sign in</Link>
      </p>
    </form>
  );
}
