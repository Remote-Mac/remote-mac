export class ApiError extends Error {
  constructor(status, detail) {
    super(`HTTP ${status}`);
    this.status = status;
    // The `detail` message of the response, if there is one
    this.detail = detail;
  }
}

function redirectToLogin() {
  const next = location.pathname + location.search;
  location.assign(`/login?${new URLSearchParams({ next })}`);
}

async function request(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (!response.ok) {
    let detail;

    try {
      detail = (await response.json()).detail;
    } catch {
      // The body is not JSON, so there is no reason to add
    }

    // The session is gone: sign in again and come back to this page
    if (response.status === 401) {
      redirectToLogin();
    }

    throw new ApiError(response.status, detail);
  }

  const text = await response.text();
  return text ? JSON.parse(text) : null;
}

export const api = {
  machines: () => request("GET", "/api/machines"),
  reservations: () => request("GET", "/api/reservations"),
  availability: (machine, start) =>
    request("POST", "/api/availability", { machine, start }),
  createReservation: (machine, start, end) =>
    request("POST", "/api/reservations", { machine, start, end }),
};

export const adminApi = {
  users: () => request("GET", "/api/admin/users/"),
  createUser: (user) => request("POST", "/api/admin/users/", user),
  updateUser: (oldUser, newUser) =>
    request("PUT", "/api/admin/users/", { old: oldUser, new: newUser }),
  deleteUser: (user) => request("POST", "/api/admin/users/delete", user),

  machines: () => request("GET", "/api/admin/machines/"),
  createMachine: (machine) => request("POST", "/api/admin/machines/", machine),
  updateMachine: (oldMachine, newMachine) =>
    request("PUT", "/api/admin/machines/", {
      old: oldMachine,
      new: newMachine,
    }),
  deleteMachine: (id) => request("POST", "/api/admin/machines/delete", { id }),

  reservations: () => request("GET", "/api/admin/reservations/"),
  createReservation: (reservation) =>
    request("POST", "/api/admin/reservations/", reservation),
  updateReservation: (oldReservation, newReservation) =>
    request("PUT", "/api/admin/reservations/", {
      old: oldReservation,
      new: newReservation,
    }),
  cancelReservation: (id) =>
    request("POST", "/api/admin/reservations/cancel", { id }),
  // Ends the session on the machine, which disconnects the user. The server
  // answers 200 even when the machine is unreachable, so check the status
  // of the reservation afterwards.
  endSession: (reservationId) =>
    request("POST", "/api/admin/reservations/end-session", {
      reservation_id: reservationId,
    }),
};
