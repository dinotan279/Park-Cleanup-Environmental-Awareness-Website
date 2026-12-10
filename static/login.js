// Login page: show/hide password and a busy state. The form still submits normally.
(() => {
  const form = document.getElementById("loginForm");
  if (!form) return;
  const password = document.getElementById("password");
  const eye = document.getElementById("showPassword");
  const button = document.getElementById("loginButton");
  const text = document.getElementById("loginText");

  const showPassword = (show) => {
    password.type = show ? "text" : "password";
    eye.setAttribute("aria-pressed", show);
    eye.setAttribute("aria-label", show ? "Hide password" : "Show password");
  };
  eye.hidden = false; // only useful when this script runs
  eye.addEventListener("click", () => showPassword(password.type === "password"));

  password.addEventListener("input", () => {
    password.classList.remove("is-wrong");
    password.removeAttribute("aria-invalid");
  });

  const busy = (on) => {
    button.disabled = on;
    text.textContent = on ? "Logging in…" : "Log in";
  };
  form.addEventListener("submit", () => {
    showPassword(false); // so the browser still treats it as a password
    busy(true);
  });
  // Coming back with the Back button must not leave the button stuck.
  addEventListener("pageshow", () => busy(false));
})();
