import { adminApi } from "../api.js";
import { getText, setDocumentLanguage, translateDOM } from "../i18n.js";
import {
  badge,
  el,
  emptyToNull,
  getModal,
  saveErrorText,
  showFormStatus,
  showStatus,
} from "../admin/utils.js";

const STATUSES = ["unset", "online", "offline"];

const statusStyles = {
  unset: "bg-secondary-subtle text-secondary-emphasis",
  online: "bg-success-subtle text-success-emphasis",
  offline: "bg-danger-subtle text-danger-emphasis",
};

const machineList = document.getElementById("machine-list");
const form = document.getElementById("machine-form");
const formTitle = document.getElementById("machine-modal-title");
const tokenHint = document.getElementById("machine-token-hint");
const deleteText = document.getElementById("delete-text");
const deleteStatus = document.getElementById("delete-status-container");

let machines = [];
// The machine being edited (as listed by the server), or `null` when creating
let editedMachine = null;
// The machine waiting for a delete confirmation
let deletedMachine = null;

// Same as the server: hex-encoded SHA-256 of the UTF-8 token
async function hashToken(token) {
  const bytes = new TextEncoder().encode(token);
  const digest = await crypto.subtle.digest("SHA-256", bytes);

  return Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
}

function fillStatusSelect(select, value) {
  select.replaceChildren(
    ...STATUSES.map((status) => {
      const option = el("option", "", getText(status));
      option.value = status;
      option.selected = status === value;
      return option;
    }),
  );
}

function createRow(machine) {
  const row = el("tr");

  const status = el("td");
  status.append(badge(getText(machine.status), statusStyles[machine.status]));

  const physical = el("td");
  physical.append(
    badge(
      getText(machine.physical_status),
      statusStyles[machine.physical_status],
    ),
  );

  const actions = el("td", "text-end text-nowrap");

  const edit = el(
    "button",
    "btn btn-sm btn-outline-secondary me-2",
    getText("Edit"),
  );
  edit.type = "button";
  edit.addEventListener("click", () => openEditor(machine));

  const remove = el(
    "button",
    "btn btn-sm btn-outline-danger",
    getText("Delete"),
  );
  remove.type = "button";
  remove.addEventListener("click", () => openDeleteConfirmation(machine));

  actions.append(edit, remove);

  row.append(
    el("td", "text-break fw-semibold", machine.id),
    el("td", "text-break small text-body-secondary", machine.remote_id ?? "—"),
    status,
    physical,
    actions,
  );

  return row;
}

function renderMachines() {
  const sorted = machines.toSorted((a, b) => a.id.localeCompare(b.id));
  machineList.replaceChildren(...sorted.map(createRow));
}

async function loadMachines() {
  showStatus(getText("Loading the list of machines..."));

  try {
    machines = await adminApi.machines();
    renderMachines();

    if (machines.length) {
      showStatus();
    } else {
      showStatus(getText("There are no machines yet"));
    }
  } catch (err) {
    console.error("Loading machines failed:", err);
    showStatus(getText("Failed to load the list of machines"), true);
  }
}

function openEditor(machine) {
  editedMachine = machine;

  formTitle.textContent = getText(machine ? "Edit machine" : "Add machine");
  form.elements.machine_id.value = machine?.id ?? "";
  form.elements.remote_id.value = machine?.remote_id ?? "";
  form.elements.token.value = "";
  form.elements.token.required = !machine;
  tokenHint.textContent = machine
    ? getText("Leave empty to keep the current token")
    : "";

  // A new machine always starts with unset statuses
  document.getElementById("machine-statuses").hidden = !machine;
  fillStatusSelect(form.elements.status, machine?.status ?? "unset");
  fillStatusSelect(
    form.elements.physical_status,
    machine?.physical_status ?? "unset",
  );

  showFormStatus();
  getModal("machine-modal").show();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const id = emptyToNull(form.elements.machine_id.value);
  const token = form.elements.token.value;

  if (!id || (!editedMachine && !token)) {
    showFormStatus(getText("Fill in the machine ID and the access token"));
    return;
  }

  const submit = form.querySelector('[type="submit"]');
  submit.disabled = true;

  try {
    if (editedMachine) {
      const updated = await adminApi.updateMachine(editedMachine, {
        ...editedMachine,
        id,
        remote_id: emptyToNull(form.elements.remote_id.value),
        token_hash: token ? await hashToken(token) : editedMachine.token_hash,
        status: form.elements.status.value,
        physical_status: form.elements.physical_status.value,
      });
      machines = machines.map((m) => (m === editedMachine ? updated : m));
    } else {
      const created = await adminApi.createMachine({
        id,
        remote_id: emptyToNull(form.elements.remote_id.value),
        token_plaintext: token,
      });
      machines = [...machines, created];
    }

    showStatus();
    renderMachines();
    getModal("machine-modal").hide();
  } catch (err) {
    console.error("Saving machine failed:", err);
    showFormStatus(saveErrorText(err));
  } finally {
    submit.disabled = false;
  }
});

function openDeleteConfirmation(machine) {
  deletedMachine = machine;

  deleteText.textContent = getText("Delete {name}? This cannot be undone", {
    name: machine.id,
  });
  deleteStatus.classList.add("d-none");

  getModal("delete-modal").show();
}

document
  .getElementById("delete-confirm")
  .addEventListener("click", async () => {
    const button = document.getElementById("delete-confirm");
    button.disabled = true;

    try {
      await adminApi.deleteMachine(deletedMachine.id);
      machines = machines.filter((m) => m !== deletedMachine);
      showStatus(machines.length ? "" : getText("There are no machines yet"));
      renderMachines();
      getModal("delete-modal").hide();
    } catch (err) {
      console.error("Deleting machine failed:", err);
      document.getElementById("delete-status-text").textContent = getText(
        "Failed to delete. The machine may still have reservations",
      );
      deleteStatus.classList.remove("d-none");
    } finally {
      button.disabled = false;
    }
  });

document
  .getElementById("add-machine")
  .addEventListener("click", () => openEditor(null));

setDocumentLanguage();
translateDOM();
loadMachines();
