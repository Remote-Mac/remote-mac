import { adminApi } from "../api.js";
import { getText, setDocumentLanguage, translateDOM } from "../i18n.js";
import {
  el,
  emptyToNull,
  getModal,
  saveErrorText,
  showFormStatus,
  showStatus,
} from "../admin/utils.js";

const userList = document.getElementById("user-list");
const form = document.getElementById("user-form");
const formTitle = document.getElementById("user-modal-title");
const deleteText = document.getElementById("delete-text");
const deleteStatus = document.getElementById("delete-status-container");

let users = [];
// The user being edited (as listed by the server), or `null` when creating
let editedUser = null;
// The user waiting for a delete confirmation
let deletedUser = null;

function userName(user) {
  return user.email ?? user.google_id;
}

function identifiers(user) {
  return { email: user.email, google_id: user.google_id };
}

async function updateUser(user, changes) {
  return adminApi.updateUser(identifiers(user), { ...user, ...changes });
}

function createSwitch(user, field, label) {
  const wrapper = el("div", "form-check form-switch mb-0");
  const input = el("input", "form-check-input");

  input.type = "checkbox";
  input.role = "switch";
  input.checked = user[field];
  input.ariaLabel = `${label}: ${userName(user)}`;

  input.addEventListener("change", async () => {
    input.disabled = true;

    try {
      const updated = await updateUser(user, { [field]: input.checked });
      users = users.map((u) => (u === user ? updated : u));
      showStatus();
      renderUsers();
    } catch (err) {
      console.error("Updating user failed:", err);
      input.checked = !input.checked;
      input.disabled = false;
      showStatus(saveErrorText(err), true);
    }
  });

  wrapper.append(input);
  return wrapper;
}

function createRow(user) {
  const row = el("tr");

  row.append(
    el("td", "text-break", user.email ?? "—"),
    el("td", "text-break small text-body-secondary", user.google_id ?? "—"),
  );

  const enabled = el("td");
  enabled.append(createSwitch(user, "is_enabled", getText("Enabled")));

  const admin = el("td");
  admin.append(createSwitch(user, "is_admin", getText("Admin")));

  const actions = el("td", "text-end text-nowrap");

  const edit = el(
    "button",
    "btn btn-sm btn-outline-secondary me-2",
    getText("Edit"),
  );
  edit.type = "button";
  edit.addEventListener("click", () => openEditor(user));

  const remove = el(
    "button",
    "btn btn-sm btn-outline-danger",
    getText("Delete"),
  );
  remove.type = "button";
  remove.addEventListener("click", () => openDeleteConfirmation(user));

  actions.append(edit, remove);
  row.append(enabled, admin, actions);

  return row;
}

function renderUsers() {
  const sorted = users.toSorted((a, b) =>
    userName(a).localeCompare(userName(b)),
  );

  userList.replaceChildren(...sorted.map(createRow));
}

async function loadUsers() {
  showStatus(getText("Loading users..."));

  try {
    users = await adminApi.users();
    renderUsers();

    if (users.length) {
      showStatus();
    } else {
      showStatus(getText("There are no users yet"));
    }
  } catch (err) {
    console.error("Loading users failed:", err);
    showStatus(getText("Failed to load users"), true);
  }
}

function openEditor(user) {
  editedUser = user;

  formTitle.textContent = getText(user ? "Edit user" : "Add user");
  form.elements.email.value = user?.email ?? "";
  form.elements.google_id.value = user?.google_id ?? "";
  form.elements.is_enabled.checked = user?.is_enabled ?? true;
  form.elements.is_admin.checked = user?.is_admin ?? false;
  showFormStatus();

  getModal("user-modal").show();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const body = {
    email: emptyToNull(form.elements.email.value),
    google_id: emptyToNull(form.elements.google_id.value),
    is_enabled: form.elements.is_enabled.checked,
    is_admin: form.elements.is_admin.checked,
  };

  if (!body.email && !body.google_id) {
    showFormStatus(getText("Fill in the email or the Google ID"));
    return;
  }

  const submit = form.querySelector('[type="submit"]');
  submit.disabled = true;

  try {
    if (editedUser) {
      const updated = await adminApi.updateUser(identifiers(editedUser), body);
      users = users.map((u) => (u === editedUser ? updated : u));
    } else {
      users = [...users, await adminApi.createUser(body)];
    }

    showStatus();
    renderUsers();
    getModal("user-modal").hide();
  } catch (err) {
    console.error("Saving user failed:", err);
    showFormStatus(saveErrorText(err));
  } finally {
    submit.disabled = false;
  }
});

function openDeleteConfirmation(user) {
  deletedUser = user;

  deleteText.textContent = getText("Delete {name}? This cannot be undone", {
    name: userName(user),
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
      await adminApi.deleteUser(identifiers(deletedUser));
      users = users.filter((u) => u !== deletedUser);
      showStatus(users.length ? "" : getText("There are no users yet"));
      renderUsers();
      getModal("delete-modal").hide();
    } catch (err) {
      console.error("Deleting user failed:", err);
      document.getElementById("delete-status-text").textContent =
        getText("Failed to delete");
      deleteStatus.classList.remove("d-none");
    } finally {
      button.disabled = false;
    }
  });

document
  .getElementById("add-user")
  .addEventListener("click", () => openEditor(null));

setDocumentLanguage();
translateDOM();
loadUsers();
