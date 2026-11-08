import { localeText } from "./locale.js";

export const LOCALE = navigator.language;
export const LANGUAGE = LOCALE.split(/[-_]/)[0].toLowerCase();

export function getText(text, params) {
  const translated =
    localeText.get(LANGUAGE)?.get(text) ??
    localeText.get("en")?.get(text) ??
    text;
  if (!params) return translated;

  return translated.replace(/\{(\w+)\}/g, (match, key) =>
    Object.hasOwn(params, key) ? String(params[key]) : match,
  );
}

export function setDocumentLanguage() {
  document.documentElement.lang = LANGUAGE;
}

function normalize(s) {
  return s.replace(/\s+/g, " ").trim();
}

export function translateDOM() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = getText(normalize(el.textContent ?? ""));
  });
}

const dateTimeFormat = new Intl.DateTimeFormat(LOCALE, {
  year: "numeric",
  month: "short",
  day: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZoneName: "short",
});

const timeFormat = new Intl.DateTimeFormat(LOCALE, {
  timeStyle: "short",
});

export const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;

export function formatDateTimeRange(start, end) {
  return dateTimeFormat.formatRange(start, end);
}

export function formatTimeRange(start, end) {
  const sameDay = start.toDateString() === end.toDateString();
  return (sameDay ? timeFormat : dateTimeFormat).formatRange(start, end);
}
