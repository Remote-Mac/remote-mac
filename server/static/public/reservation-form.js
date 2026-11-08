import { api } from "./api.js";
import { formatTimeRange, getText, timeZone } from "./i18n.js";

const modalElement = document.getElementById("reservation-modal");

const formElement = document.getElementById("reservation-form");
const machineSelect = formElement.elements.machine;
const dateInput = formElement.elements.date;
const startInput = formElement.elements.start;
const endInput = formElement.elements.end;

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

function showStatus(text = "", alert = false) {
  const cl = document.getElementById("form-status-container").classList;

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

  document.getElementById("form-status-text").textContent = text;
}

function showValidationStatus(text = "", alert = false) {
  const cl = document.getElementById(
    "form-validation-status-container",
  ).classList;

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

  document.getElementById("form-validation-status-text").textContent = text;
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
    showStatus(getText("Failed to load the list of machines"), (alert = true));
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
      dateInput.value,
      timeZone,
    );

    availability = slots.map(({ start, end }) => ({
      start: new Date(start),
      end: new Date(end),
    }));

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
    showStatus(getText("Failed to load availability"), (alert = true));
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
  showValidationStatus(note, (alert = true));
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

  try {
    const reservation = await api.createReservation({
      machine: machineSelect.value,
      start: start.toISOString(),
      end: end.toISOString(),
    });

    bootstrap.Modal.getInstance(modalElement).hide();

    return reservation;
  } catch (err) {
    console.error("Creating reservation failed:", err);
    showStatus(err, (alert = true));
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
    onSubmit(reservation);
  });
}
