// Page « Mon compte » : changement du mot de passe.

const passwordForm = document.getElementById("password-form");
const submitButton = document.getElementById("submit");
const message = document.getElementById("message");
const success = document.getElementById("success");

async function onSubmit(event) {
  event.preventDefault();
  message.hidden = true;
  success.hidden = true;
  const current = document.getElementById("current-password").value;
  const next = document.getElementById("new-password").value;
  if (next !== document.getElementById("confirm-password").value) {
    message.textContent = "Les deux nouveaux mots de passe ne sont pas identiques.";
    message.hidden = false;
    return;
  }
  submitButton.disabled = true;
  try {
    await api("/api/auth/password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current_password: current, new_password: next }),
    });
    passwordForm.reset();
    success.hidden = false;
  } catch (error) {
    message.textContent = error.message;
    message.hidden = false;
  } finally {
    submitButton.disabled = false;
  }
}

requireUser()
  .then((user) => {
    document.getElementById("username").textContent = user.username;
    passwordForm.addEventListener("submit", onSubmit);
  })
  .catch(() => {});
