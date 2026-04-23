/**
 * Receptor SSO do NextGen Imob (parent) via postMessage.
 * Origens permitidas: Vite local e produção (ajuste NEXTGEN_ORIGIN se necessário).
 */
(function () {
  var allowed = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
  ];
  if (typeof window.NEXTGEN_ORIGIN === "string" && window.NEXTGEN_ORIGIN) {
    allowed.push(window.NEXTGEN_ORIGIN.replace(/\/$/, ""));
  }

  window.addEventListener("message", function (event) {
    if (!event || !event.origin) return;
    if (allowed.indexOf(event.origin) === -1) return;
    var data = event.data;
    if (!data || data.type !== "AUTH_TOKEN" || !data.token) return;
    try {
      localStorage.setItem("access_token", data.token);
    } catch (e) {
      console.warn("[embed-auth] localStorage:", e);
    }
    window.dispatchEvent(
      new CustomEvent("auth:token-received", { detail: { token: data.token } })
    );
  });
})();
