import { getText } from "./i18n.js";

const ERROR_MESSAGES = {
  400: "Invalid sign-in request. Please try again",
  403: "This Google account is not allowed to access the system",
};
const DEFAULT_ERROR = "Sign-in failed. Please try again";

const errorBox = document.getElementById("login-error");

const next = new URLSearchParams(location.search).get("next");

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove("d-none");
}

window.handleCredentialResponse = async ({ credential }) => {
  errorBox.textContent = "";
  errorBox.classList.add("d-none");

  try {
    const response = await fetch("/api/auth/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ credential, next }),
    });

    if (!response.ok) {
      console.error(`Sign-in failed: HTTP ${response.status}`);
      showError(getText(ERROR_MESSAGES[response.status] ?? DEFAULT_ERROR));
      return;
    }

    const { redirect } = await response.json();
    window.location.replace(redirect);
  } catch (err) {
    console.error("Sign-in failed:", err);
    showError(getText(DEFAULT_ERROR));
  }
};
