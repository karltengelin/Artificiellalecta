/* Dialogytan (projekt 12 steg 2): förslag fyller rutan, Enter skickar och Skift+Enter ger ny rad.
   Inget skickas av sig självt: ett förslag blir en fråga först när operatören trycker på Skicka.
   Sidochatten (steg 4) kan döljas och visas igen; valet sparas i webbläsaren, per team.
   Handläggarens vyer (steg 5) börjar med chatten stängd tills den öppnas första gången. */
(() => {
  const CLOSED = "certa-sidochatt-dold";
  const host = () => document.querySelector("[data-sidechat-host].actuary-body--side");
  const key = element => element?.dataset.sidechatStore || CLOSED;
  const stored = () => {
    const element = host();
    const value = localStorage.getItem(key(element));
    return value === null ? element?.dataset.sidechatDefault === "closed" : value === "1";
  };
  const show = closed => {
    const element = host();
    if (!element) return;
    element.classList.toggle("is-closed", closed);
    const open = element.querySelector(".sidechat__open");
    if (open) open.hidden = !closed;
  };
  try { show(stored()); } catch { /* utan lagring gäller sidans eget utgångsläge */ }
  document.addEventListener("htmx:afterSettle", () => {
    try { show(stored()); } catch { /* som ovan */ }
  });
  document.addEventListener("click", event => {
    const toggle = event.target.closest("[data-sidechat-toggle]");
    if (toggle) {
      const closed = !host()?.classList.contains("is-closed");
      show(closed);
      try { localStorage.setItem(key(host()), closed ? "1" : "0"); } catch { /* som ovan */ }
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
