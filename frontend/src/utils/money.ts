export function groupDigits(value: number): string {
  const digits = Math.trunc(Math.abs(value)).toString();
  if (digits.length <= 3) return digits;
  const tail = digits.slice(-3);
  let head = digits.slice(0, -3);
  const parts: string[] = [];
  while (head.length > 2) {
    parts.unshift(head.slice(-2));
    head = head.slice(0, -2);
  }
  if (head) parts.unshift(head);
  return `${parts.join(",")},${tail}`;
}

export function formatMoney(paisa: number, currency = "PKR"): string {
  const negative = paisa < 0;
  const abs = Math.abs(Math.trunc(paisa));
  const rupees = Math.trunc(abs / 100);
  const rem = abs % 100;
  const prefix = currency === "PKR" ? "Rs " : `${currency} `;
  return `${negative ? "-" : ""}${prefix}${groupDigits(rupees)}.${String(rem).padStart(2, "0")}`;
}

export function formatQty(millis: number): string {
  const negative = millis < 0;
  const abs = Math.abs(Math.trunc(millis));
  const whole = Math.trunc(abs / 1000);
  const frac = abs % 1000;
  const text = frac === 0 ? String(whole) : `${whole}.${String(frac).padStart(3, "0").replace(/0+$/, "")}`;
  return `${negative ? "-" : ""}${text}`;
}

export function rupeesToPaisa(input: string): number | null {
  const trimmed = input.trim();
  if (!/^\d+(\.\d{1,2})?$/.test(trimmed)) return null;
  const [whole, fraction = ""] = trimmed.split(".");
  return Number(whole) * 100 + Number((fraction + "00").slice(0, 2));
}

export function qtyToMillis(input: string): number | null {
  const trimmed = input.trim();
  if (!/^\d+(\.\d{1,3})?$/.test(trimmed)) return null;
  const [whole, fraction = ""] = trimmed.split(".");
  return Number(whole) * 1000 + Number((fraction + "000").slice(0, 3));
}

export function paisaToInput(paisa: number): string {
  const abs = Math.abs(Math.trunc(paisa));
  const whole = Math.trunc(abs / 100);
  const rem = abs % 100;
  const text = rem === 0 ? String(whole) : `${whole}.${String(rem).padStart(2, "0")}`;
  return paisa < 0 ? `-${text}` : text;
}

export function millisToInput(millis: number): string {
  return formatQty(millis);
}

export function unitPricePaisa(totalPaisa: number, quantityMillis: number): number {
  if (quantityMillis <= 0) return 0;
  return Math.trunc((totalPaisa * 1000) / quantityMillis);
}
