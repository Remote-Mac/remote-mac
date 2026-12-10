export class ApiError extends Error {
  constructor(status) {
    super(`HTTP ${status}`);
    this.status = status;
  }
}

async function request(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (!response.ok) {
    throw new ApiError(response.status);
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
};
