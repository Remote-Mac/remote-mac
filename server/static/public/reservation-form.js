import { api } from "./api.js";
import { errorText } from "./errors.js";
import { formatTimeRange, getText, timeZone } from "./i18n.js";

const modalElement = document.getElementById("reservation-modal");

const formElement = document.getElementById("reservation-form");
const machineSelect = formElement.elements.machine;
const dateInput = formElement.elements.date;
const startInput = formElement.elements.start;
const endInput = formElement.elements.end;

// The server accepts a start time this much before the current minute
const PAST_TOLERANCE_MS = 20_000;

let availability = new Array();

function pad(number) {
  return String(number).padStart(2, "0");
}

function toDateString(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function toDate(date, time) {
  return new Date(`${date}T${time}`);
}

function floorToMinute(date) {
  const floored = new Date(date);
  floored.setSeconds(0, 0);
  return floored;
}

function _showStatus(containerElement, textElement, text, alert) {
  if (text) {
    containerElement.classList.remove("d-none");
  } else {
    containerElement.classList.add("d-none");
  }

  if (alert) {
    containerElement.classList.add("alert-danger");
    containerElement.classList.remove("alert-secondary");
  } else {
    containerElement.classList.add("alert-secondary");
    containerElement.classList.remove("alert-danger");
  }

  textElement.textContent = text;
}

function showStatus(text = "", alert = false) {
  _showStatus(
    document.getElementById("form-status-container"),
    document.getElementById("form-status-text"),
    text,
    alert,
  );
}

function showValidationStatus(text = "") {
  _showStatus(
    document.getElementById("form-validation-status-container"),
    document.getElementById("form-validation-status-text"),
    text,
    true,
  );
}

async function loadMachines() {
  showStatus(getText("Loading the list of machines..."));

  try {
    const machines = await api.machines();

    machineSelect.replaceChildren(
      ...machines.map((name) => new Option(name, name)),
    );
  } catch (err) {
    console.error("Loading machines failed:", err);
    showStatus(errorText(err, "Failed to load the list of machines"), true);
  }
}

async function resetMachines() {
  machineSelect.replaceChildren();
}

async function loadAvailability() {
  if (!machineSelect.value || !dateInput.value) {
    return;
  }

  showStatus(getText("Loading availability..."));

  try {
    const slots = await api.availability(
      machineSelect.value,
      toDate(dateInput.value, "00:00:00"),
    );

    // Time that has already passed can't be reserved
    const now = floorToMinute(new Date());

    availability = slots
      .map(({ start, end }) => ({
        start: new Date(Math.max(new Date(start), now)),
        end: new Date(end),
      }))
      .filter(({ start, end }) => start < end);

    if (!availability.length) {
      showStatus(getText("No free time on this day"));
      await resetAvailability();
      return;
    }

    const label = document.createElement("div");
    label.className = "text-body-secondary mb-1";
    label.textContent = getText("Available:");

    const badges = availability.map(({ start, end }) => {
      const badge = document.createElement("span");
      badge.className =
        "badge bg-secondary-subtle text-secondary-emphasis fw-normal font-monospace me-1";
      badge.textContent = formatTimeRange(start, end);
      return badge;
    });

    document.getElementById("availability").replaceChildren(label, ...badges);

    showStatus();
  } catch (err) {
    console.error("Loading availability failed:", err);
    showStatus(errorText(err, "Failed to load availability"), true);
  }
}

async function resetAvailability() {
  document.getElementById("availability").replaceChildren();
}

function getValidationNote() {
  if (
    !machineSelect.value ||
    !dateInput.value ||
    !startInput.value ||
    !endInput.value
  ) {
    return getText("Fill in all the fields");
  }

  let start = toDate(dateInput.value, startInput.value);
  let end = toDate(dateInput.value, endInput.value);

  if (start >= end) {
    return getText("The end time must be after the start time");
  }

  // The same rule as on the server
  if (floorToMinute(new Date()) - start > PAST_TOLERANCE_MS) {
    return getText("The start time is in the past");
  }

  let isAvailable = availability.some(
    (slot) => slot.start <= start && end <= slot.end,
  );
  if (!isAvailable) {
    return getText("The selected time range is not available for reservation");
  }

  return "";
}

function validate() {
  let note = getValidationNote();
  showValidationStatus(note);
  formElement.querySelector("[type=submit]").disabled = !!note;
}

async function resetForm() {
  showStatus();
  showValidationStatus();

  formElement.reset();

  await resetMachines();
  await resetAvailability();

  dateInput.value = toDateString(new Date());
  dateInput.min = dateInput.value;

  await loadMachines();
  await loadAvailability();

  validate();
}

async function submitForm(event) {
  event.preventDefault();

  let start = toDate(dateInput.value, startInput.value);
  let end = toDate(dateInput.value, endInput.value);

  const submit = formElement.querySelector("[type=submit]");
  // Don't send the same reservation twice
  submit.disabled = true;

  try {
    const reservation = await api.createReservation(
      machineSelect.value,
      start.toISOString(),
      end.toISOString(),
    );

    bootstrap.Modal.getInstance(modalElement).hide();

    return reservation;
  } catch (err) {
    console.error("Creating reservation failed:", err);

    // What the form shows may be out of date: another reservation was made
    // or a machine was removed since it was loaded
    if (err.detail === "Time range is not available for reservation") {
      await loadAvailability();
    } else if (err.detail === "Bad machine ID") {
      await loadMachines();
      await loadAvailability();
    }

    showStatus(errorText(err, "Failed to create the reservation"), true);
  } finally {
    validate();
  }
}

export function initReservationForm(onSubmit) {
  document.getElementById("timezone-hint").textContent = getText(
    "Times are in your time zone ({tzname})",
    { tzname: timeZone },
  );

  modalElement.addEventListener("show.bs.modal", async () => {
    resetForm();
  });

  machineSelect.addEventListener("change", () => {
    loadAvailability();
    validate();
  });
  dateInput.addEventListener("change", () => {
    loadAvailability();
    validate();
  });
  startInput.addEventListener("input", () => {
    validate();
  });
  endInput.addEventListener("input", () => {
    validate();
  });

  formElement.addEventListener("submit", async (event) => {
    const reservation = await submitForm(event);

    // Nothing was created if the request failed
    if (reservation) {
      onSubmit(reservation);
    }
  });
}
