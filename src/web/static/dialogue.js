/* Dialogytan (projekt 12 steg 2): förslag fyller rutan, Enter skickar och Skift+Enter ger ny rad.
   Inget skickas av sig självt: ett förslag blir en fråga först när operatören trycker på Skicka.
   Sidochatten (steg 4) kan döljas och visas igen; valet sparas i webbläsaren. */
(() => {
  const CLOSED = "certa-sidochatt-dold";
  const host = () => document.querySelector("[data-sidechat-host].actuary-body--side");
  const show = closed => {
    const element = host();
    if (!element) return;
    element.classList.toggle("is-closed", closed);
    const open = element.querySelector(".sidechat__open");
    if (open) open.hidden = !closed;
  };
  try { show(localStorage.getItem(CLOSED) === "1"); } catch { /* utan lagring visas sidochatten */ }
  document.addEventListener("htmx:afterSettle", () => {
    try { show(localStorage.getItem(CLOSED) === "1"); } catch { /* som ovan */ }
  });
  document.addEventListener("click", event => {
    const toggle = event.target.closest("[data-sidechat-toggle]");
    if (toggle) {
      const closed = !host()?.classList.contains("is-closed");
      show(closed);
      try { localStorage.setItem(CLOSED, closed ? "1" : "0"); } catch { /* som ovan */ }
      if (!closed) document.getElementById("sidechat-message")?.focus();
      return;
    }
    const suggestion = event.target.closest("[data-suggest]");
    if (!suggestion) return;
    const field = document.querySelector("[data-dialogue-composer] textarea");
    if (!field) return;
    field.value = suggestion.dataset.suggest;
    field.focus();
    field.setSelectionRange(field.value.length, field.value.length);
  });
  document.addEventListener("keydown", event => {
    const field = event.target.closest("[data-dialogue-composer] textarea");
    if (!field || event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    if (field.value.trim()) field.form.requestSubmit();
  });
  document.addEventListener("submit", event => {
    const form = event.target.closest("[data-dialogue-composer]");
    if (!form) return;
    const send = form.querySelector("button[type=submit]");
    if (send) send.disabled = true;
  });
})();
