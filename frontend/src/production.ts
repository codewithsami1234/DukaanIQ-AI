/** Production builds must be given an https API origin. Dev may leave the URL empty and use the Vite proxy. */
export function productionApiUrlProblem(url: string | undefined, prod: boolean): string | null {
  if (!prod) return null;
  const value = (url ?? "").trim().replace(/\/$/, "");
  if (!value) return "VITE_API_URL is required in production and must be the https API origin.";
  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    return "VITE_API_URL must be an absolute https URL in production.";
  }
  const host = parsed.hostname.toLowerCase();
  if (parsed.protocol !== "https:" || host === "localhost" || host === "127.0.0.1" || host === "::1") {
    return "VITE_API_URL must be an https backend origin in production, not localhost.";
  }
  return null;
}
