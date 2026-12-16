import { adminApi } from "../api.js";
import {
  LOCALE,
  getText,
  setDocumentLanguage,
  timeZone,
  translateDOM,
} from "../i18n.js";
import {
  badge,
  el,
  getModal,
  saveErrorText,
  showFormStatus,
  showStatus,
} from "./utils.js";

const STATUSES = ["planned", "started", "ended", "canceled"];
const TYPES = ["user", "admin", "onsite", "unavailable"];

const statusStyles = {
  planned: "bg-primary-subtle text-primary-emphasis",
  started: "bg-success-subtle text-success-emphasis",
  ended: "bg-secondary-subtle text-secondary-emphasis",
  canceled: "bg-danger-subtle text-danger-emphasis",
};

const dateTimeFormat = new Intl.DateTimeFormat(LOCALE, {
  dateStyle: "medium",
  timeStyle: "short",
});

const reservationList = document.getElementById("reservation-list");
const form = document.getElementById("reservation-form");
const formTitle = document.getElementById("reservation-modal-title");
const showFinished = document.getElementById("show-finished");

const confirmTitle = document.getElementById("confirm-modal-title");
const confirmText = document.getElementById("confirm-text");
const confirmButton = document.getElementById("confirm-button");
const confirmStatus = document.getElementById("confirm-status-container");

let reservations = [];
let machines = [];
// Only users with a Google ID can have reservations
let users = [];
// The reservation being edited (as listed by the server), or `null` when
// creating
let editedReservation = null;
// What the confirmation window is about: `{ kind: "cancel" | "end", reservation }`
let pending = null;

function pad(number) {
  return String(number).padStart(2, "0");
}

// The value of `<input type="datetime-local">`: local time, minutes only
function toInputValue(date) {
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}

function userName(googleId) {
  const user = users.find((u) => u.google_id === googleId);
  return user?.email ?? googleId;
}

function isActive(reservation) {
  return reservation.status === "planned" || reservation.status === "started";
}

function fillSelect(select, options, value) {
  select.replaceChildren(
    ...options.map(({ value: optionValue, label }) => {
      const option = el("option", "", label);
      option.value = optionValue;
      option.selected = optionValue === value;
      return option;
    }),
  );
}

function createRow(reservation) {
  const row = el("tr");

  const type = el("td");
  type.append(
    badge(
      getText(reservation.type),
      "bg-secondary-subtle text-secondary-emphasis",
    ),
  );

  const status = el("td");
  status.append(
    badge(getText(reservation.status), statusStyles[reservation.status]),
  );

  const actions = el("td", "text-end text-nowrap");

  const edit = el(
    "button",
    "btn btn-sm btn-outline-secondary me-2",
    getText("Edit"),
  );
  edit.type = "button";
  edit.addEventListener("click", () => openEditor(reservation));

  // Only a planned reservation can be canceled and only a started one can be ended
  const cancel = el(
    "button",
    "btn btn-sm btn-outline-warning me-2",
    getText("Cancel the reservation"),
  );
  cancel.type = "button";
  cancel.disabled = reservation.status !== "planned";
  cancel.addEventListener("click", () =>
    openConfirmation("cancel", reservation),
  );

  const end = el(
    "button",
    "btn btn-sm btn-outline-danger",
    getText("End the session"),
  );
  end.type = "button";
  end.disabled = reservation.status !== "started";
  end.addEventListener("click", () => openConfirmation("end", reservation));

  actions.append(edit, cancel, end);

  row.append(
    el("td", "fw-semibold", reservation.machine_id),
    el("td", "", userName(reservation.user_google_id)),
    el("td", "", dateTimeFormat.format(new Date(reservation.start))),
    el("td", "", dateTimeFormat.format(new Date(reservation.end))),
    type,
    status,
    actions,
  );

  return row;
}

function renderReservations() {
  const shown = reservations.filter((r) => showFinished.checked || isActive(r));

  // The server sorts by start time, oldest first
  reservationList.replaceChildren(...shown.map(createRow));

  if (!reservations.length) {
    showStatus(getText("There are no reservations yet"));
  } else if (!shown.length) {
    showStatus(getText("There are no active reservations"));
  } else {
    showStatus();
  }
}

async function loadReservations() {
  showStatus(getText("Loading reservations..."));

  try {
    // Machines and users are only needed for names and the edit form
    [reservations, machines, users] = await Promise.all([
      adminApi.reservations(),
      adminApi.machines(),
      adminApi.users(),
    ]);
    users = users.filter((u) => u.google_id);

    renderReservations();
  } catch (err) {
    console.error("Loading reservations failed:", err);
    showStatus(getText("Failed to load reservations"), true);
  }
}

function openEditor(reservation) {
  editedReservation = reservation;

  formTitle.textContent = getText(
    reservation ? "Edit reservation" : "Add reservation",
  );

  fillSelect(
    form.elements.machine_id,
    machines.map((m) => ({ value: m.id, label: m.id })),
    reservation?.machine_id,
  );

  const userOptions = users.map((u) => ({
    value: u.google_id,
    label: u.email ?? u.google_id,
  }));
  // A user who was deleted since the reservation was made
  if (
    reservation &&
    !userOptions.some((o) => o.value === reservation.user_google_id)
  ) {
    userOptions.push({
      value: reservation.user_google_id,
      label: reservation.user_google_id,
    });
  }
  fillSelect(
    form.elements.user_google_id,
    userOptions,
    reservation?.user_google_id,
  );

  fillSelect(
    form.elements.type,
    TYPES.map((t) => ({ value: t, label: getText(t) })),
    reservation?.type ?? "admin",
  );
  fillSelect(
    form.elements.status,
    STATUSES.map((s) => ({ value: s, label: getText(s) })),
    reservation?.status ?? "planned",
  );

  if (reservation) {
    form.elements.start.value = toInputValue(new Date(reservation.start));
    form.elements.end.value = toInputValue(new Date(reservation.end));
  } else {
    // The next full hour, for an hour
    const start = new Date();
    start.setHours(start.getHours() + 1, 0, 0, 0);
    const end = new Date(+start + 60 * 60 * 1000);

    form.elements.start.value = toInputValue(start);
    form.elements.end.value = toInputValue(end);
  }

  showFormStatus();
  getModal("reservation-modal").show();
}

// Keep the original value (with seconds) when the person didn't touch the field
function readTime(input, original) {
  if (original && input.value === toInputValue(new Date(original))) {
    return original;
  }

  return new Date(input.value).toISOString();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const { machine_id, user_google_id, type, status } = form.elements;

  if (
    !machine_id.value ||
    !user_google_id.value ||
    !form.elements.start.value ||
    !form.elements.end.value
  ) {
    showFormStatus(getText("Fill in all the fields"));
    return;
  }

  const start = readTime(form.elements.start, editedReservation?.start);
  const end = readTime(form.elements.end, editedReservation?.end);

  if (new Date(start) >= new Date(end)) {
    showFormStatus(getText("The end time must be after the start time"));
    return;
  }

  const body = {
    machine_id: machine_id.value,
    user_google_id: user_google_id.value,
    status: status.value,
    start,
    end,
    type: type.value,
  };

  const submit = form.querySelector('[type="submit"]');
  submit.disabled = true;

  try {
    if (editedReservation) {
      const updated = await adminApi.updateReservation(editedReservation, {
        ...editedReservation,
        ...body,
      });
      reservations = reservations.map((r) =>
        r === editedReservation ? updated : r,
      );
    } else {
      reservations = [...reservations, await adminApi.createReservation(body)];
    }

    // Keep the same order as the server
    reservations = reservations.toSorted(
      (a, b) => new Date(a.start) - new Date(b.start),
    );

    renderReservations();
    getModal("reservation-modal").hide();
  } catch (err) {
    console.error("Saving reservation failed:", err);
    showFormStatus(saveErrorText(err));
  } finally {
    submit.disabled = false;
  }
});

function openConfirmation(kind, reservation) {
  pending = { kind, reservation };

  const params = {
    user: userName(reservation.user_google_id),
    machine: reservation.machine_id,
  };

  if (kind === "end") {
    confirmTitle.textContent = getText("End session");
    confirmText.textContent = getText(
      "End the session of {user} on {machine}? The user will be disconnected from the computer",
      params,
    );
    confirmButton.textContent = getText("End session");
  } else {
    confirmTitle.textContent = getText("Cancel reservation");
    confirmText.textContent = getText(
      "Cancel the reservation of {user} on {machine}?",
      params,
    );
    confirmButton.textContent = getText("Cancel reservation");
  }

  confirmStatus.classList.add("d-none");
  getModal("confirm-modal").show();
}

confirmButton.addEventListener("click", async () => {
  const { kind, reservation } = pending;
  confirmButton.disabled = true;

  try {
    if (kind === "end") {
      await adminApi.endSession(reservation.id);
    } else {
      await adminApi.cancelReservation(reservation.id);
    }

    reservations = await adminApi.reservations();
    renderReservations();
    getModal("confirm-modal").hide();

    // The server answers OK even when it could not reach the computer
    const current = reservations.find((r) => r.id === reservation.id);
    if (kind === "end" && current?.status !== "ended") {
      showStatus(
        getText(
          "The computer did not confirm that the session ended. The user may still be connected",
        ),
        true,
      );
    }
  } catch (err) {
    console.error(`Reservation ${kind} failed:`, err);
    document.getElementById("confirm-status-text").textContent =
      saveErrorText(err);
    confirmStatus.classList.remove("d-none");
  } finally {
    confirmButton.disabled = false;
  }
});

document
  .getElementById("add-reservation")
  .addEventListener("click", () => openEditor(null));
showFinished.addEventListener("change", renderReservations);

document.getElementById("timezone-hint").textContent = getText(
  "Times are in your time zone ({tzname})",
  { tzname: timeZone },
);

setDocumentLanguage();
translateDOM();
loadReservations();
