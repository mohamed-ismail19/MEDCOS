/* Shared by admin-login.html, doctor-login.html and staff-login.html (portal comes from <body data-portal>) */
(() => {
  const portal = document.body.dataset.portal;
  const form = Medocs.$("#login-form"), err = Medocs.$("#err"), btn = Medocs.$("#go");

  // Already signed in with the right role? go straight to the dashboard.
  const u = Medocs.user();
  if (Medocs.api && localStorage.getItem(Medocs.TOKEN_KEY) && u && u.role === portal) location.replace(`/${portal}.html`);

  form.addEventListener("submit", async e => {
    e.preventDefault();
    err.classList.add("hidden"); btn.disabled = true; btn.textContent = "Signing in…";
    try {
      const r = await Medocs.api("/api/auth/login", { method: "POST",
        body: { username: Medocs.$("#username").value, password: Medocs.$("#password").value, portal } });
      localStorage.setItem(Medocs.TOKEN_KEY, r.token);
      localStorage.setItem(Medocs.USER_KEY, JSON.stringify(r.user));
      location.href = `/${portal}.html`;
    } catch (ex) {
      err.textContent = ex.message; err.classList.remove("hidden");
      btn.disabled = false; btn.textContent = "Sign in";
    }
  });
})();
