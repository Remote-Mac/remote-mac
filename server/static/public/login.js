// TODO: handle HTTP errors from /api/auth/verify

const next = new URLSearchParams(location.search).get("next");

function handleCredentialResponse(response) {
  console.log("doing handleCredentialResponse");

  const token = response.credential;

  console.log(`got token ${token}`);

  fetch("/api/auth/verify", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ credential: token, next }),
  }).then((response) => {
    if (!response.ok) {
      console.log("not redirecting");
      return;
    }

    console.log("redirecting");
    return response.json().then((data) => location.replace(data.redirect));
  });
}
