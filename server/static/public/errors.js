import { getText } from "./i18n.js";

// The `detail` messages the server sends when it rejects a reservation, see
// `create_reservation` and `list_availability` in routers/api/root.py. Each
// one has a translation in `locale.js`.
const KNOWN_DETAILS = new Set([
  "Bad machine ID",
  "End time must be after start time",
  "End time must not be too far in the future",
  "Reservation duration is too small",
  "Reservation duration is too large",
  "Start time must not be too far in the past",
  "Time range is not available for reservation",
  "Too many active reservations",
]);

/**
 * A text for the person about a failed request.
 *
 * @param err the error thrown by `api.js`
 * @param fallback a key in `locale.js` for when the reason is not known
 */
export function errorText(err, fallback) {
  if (err?.status === 401) {
    return getText("Your session has expired. Sign in again");
  }

  if (err?.status === 403) {
    return getText("You are not allowed to do this");
  }

  if (typeof err?.detail === "string" && KNOWN_DETAILS.has(err.detail)) {
    return getText(err.detail);
  }

  return getText(fallback);
}
