import { api } from "./api.js";
import {
  formatDateTimeRange,
  getText,
  setDocumentLanguage,
  translateDOM,
} from "./i18n.js";
import { errorText } from "./errors.js";
import { initReservationForm } from "./reservation-form.js";

function showStatus(text = "", alert = false) {
  const cl = document.getElementById("status-container").classList;

  if (text) {
    cl.remove("d-none");
  } else {
    cl.add("d-none");
  }

  if (alert) {
    cl.add("alert-danger");
    cl.remove("alert-secondary");
  } else {
    cl.add("alert-secondary");
    cl.remove("alert-danger");
  }

  document.getElementById("status-text").textContent = text;
}

const fallback_style = "fs-6 bg-secondary-subtle text-secondary-emphasis";
const status_styles = {
  planned: "fs-6 bg-info-subtle text-info-emphasis",
  started: "fs-6 bg-success-subtle text-success-emphasis",
  ended: "fs-6 bg-secondary-subtle text-secondary-emphasis",
  canceled: "fs-6 bg-danger-subtle text-danger-emphasis",
};

function createReservationCard(reservation) {
  const card = document
    .getElementById("reservation-template")
    .content.firstElementChild.cloneNode(true);

  function field(name) {
    return card.querySelector(`[data-field="${name}"]`);
  }

  function style(status) {
    return status_styles[status] ?? fallback_style;
  }

  field("machine").textContent = reservation.machine;

  field("status").className = `badge ${style(reservation.status)}`;

  field("status").textContent = getText(reservation.status);

  field("time").textContent = formatDateTimeRange(
    new Date(reservation.start),
    new Date(reservation.end),
  );

  if (reservation.status == "planned") {
    field("passwordStatus").hidden = false;
    field("passwordStatus").textContent = getText("Access password was not sent yet");
  } else if (reservation.status == "started") {
    field("passwordStatus").hidden = false;
    field("passwordStatus").textContent = getText("Access password was sent to your email");
  }

  return card;
}

async function loadReservations() {
  showStatus(getText("Loading reservations..."));

  try {
    const reservations = await api.reservations();
    const newestFirst = reservations.toSorted(
      (a, b) => new Date(b.start) - new Date(a.start),
    );

    document
      .getElementById("reservation-list")
      .replaceChildren(...newestFirst.map(createReservationCard));

    if (newestFirst.length) {
      showStatus();
    } else {
      showStatus(getText("You have no reservations yet"));
    }
  } catch (err) {
    console.error("Loading reservations failed:", err);
    showStatus(errorText(err, "Failed to load reservations"), true);
  }
}

function appendReservation(reservation) {
  showStatus();
  document
    .getElementById("reservation-list")
    .insertAdjacentElement("afterbegin", createReservationCard(reservation));
}

loadReservations();
initReservationForm(appendReservation);

setDocumentLanguage();
translateDOM();
