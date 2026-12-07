/* Dialogytan (projekt 12 steg 2): förslag fyller rutan, Enter skickar och Skift+Enter ger ny rad.
   Inget skickas av sig självt: ett förslag blir en fråga först när operatören trycker på Skicka. */
(() => {
  document.addEventListener("click", event => {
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
