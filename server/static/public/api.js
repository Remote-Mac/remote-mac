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
  availability: (machine, date, timezone) =>
    request("POST", "/api/availability", { machine, date, timezone }),
  createReservation: (reservation) =>
    request("POST", "/api/reservations", reservation),
};
