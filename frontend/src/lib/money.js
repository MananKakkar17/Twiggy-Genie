const rupees = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export function inr(amount) {
  const value = Number(amount);
  if (!Number.isFinite(value)) return "₹0";
  const sign = value < 0 ? "-" : "";
  return `${sign}₹${rupees.format(Math.abs(Math.round(value)))}`;
}

export function plural(count, one, many = `${one}s`) {
  return `${count} ${count === 1 ? one : many}`;
}

export function minutes(value) {
  const total = Math.max(0, Math.round(Number(value) || 0));
  if (total < 60) return `${total} min`;
  const hours = Math.floor(total / 60);
  const rest = total % 60;
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
}

export function countdown(seconds) {
  const total = Math.max(0, Math.floor(seconds));
  const m = Math.floor(total / 60);
  const s = String(total % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export function shortId(id) {
  return String(id || "").replace(/-/g, "").slice(0, 8);
}

export function titleCase(text) {
  return String(text || "")
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function reasonSentence(reasons = []) {
  const parts = reasons.map((reason) => (/^contains/i.test(reason) ? reason : `is ${reason}`));
  if (!parts.length) return "It does not fit your profile";
  return `It ${parts.join(" and ")}`;
}

export function seconds(ms) {
  const value = Number(ms) / 1000;
  if (!Number.isFinite(value)) return "";
  return value < 10 ? `${value.toFixed(1)}s` : `${Math.round(value)}s`;
}
