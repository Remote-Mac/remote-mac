// Helpers shared by the admin pages

import { getText } from "../i18n.js";

function setStatus(containerId, textId, text, alert) {
  const container = document.getElementById(containerId);

  container.classList.toggle("d-none", !text);
  container.classList.toggle("alert-danger", alert);
  container.classList.toggle("alert-secondary", !alert);

  document.getElementById(textId).textContent = text;
}

/** Show a message above the table. Pass no text to hide it. */
export function showStatus(text = "", alert = false) {
  setStatus("status-container", "status-text", text, alert);
}

/** Show a message inside the edit modal. Pass no text to hide it. */
export function showFormStatus(text = "", alert = true) {
  setStatus("form-status-container", "form-status-text", text, alert);
}

/** Message for a failed save/delete request. */
export function saveErrorText(err) {
  if (err?.status === 401 || err?.status === 403) {
    return getText("You are not allowed to do this. Try signing in again");
  }

  return getText("Failed to save. The values may already be in use");
}

export function getModal(id) {
  return bootstrap.Modal.getOrCreateInstance(document.getElementById(id));
}

/** `""` and whitespace-only strings become `null`. */
export function emptyToNull(value) {
  const trimmed = value.trim();
  return trimmed === "" ? null : trimmed;
}

/** Build an element with optional classes and text. */
export function el(tag, classes = "", text = "") {
  const element = document.createElement(tag);
  if (classes) element.className = classes;
  if (text) element.textContent = text;
  return element;
}

export function badge(text, style) {
  return el("span", `badge fs-6 ${style}`, text);
}
