/* Dialogytan (projekt 12 steg 2): förslag fyller rutan, Enter skickar och Skift+Enter ger ny rad.
   Inget skickas av sig självt: ett förslag blir en fråga först när operatören trycker på Skicka.
   Sidochatten (steg 4) kan döljas och visas igen; valet sparas i webbläsaren, per team.
   Handläggarens vyer (steg 5) börjar med chatten stängd tills den öppnas första gången. */
(() => {
  const CLOSED = "certa-sidochatt-dold";
  const QUESTION_HISTORY_LIMIT = 16;
  const QUESTION_SUGGESTION_LIMIT = 3;
  const suggestionLists = "[data-question-suggestions]";
  const ranked = new WeakSet();
  const submitted = new WeakSet();
  const questionKey = list => "certa-fragetyper:" + list.dataset.questionSuggestions;
  const topics = list => [...list.querySelectorAll("button[data-topic]")];
  const history = list => {
    try {
      const recent = JSON.parse(localStorage.getItem(questionKey(list)));
      return Array.isArray(recent) ? recent.slice(-QUESTION_HISTORY_LIMIT) : [];
    } catch { return []; }
  };
  const rankSuggestions = () => {
    for (const list of document.querySelectorAll(suggestionLists)) {
      if (ranked.has(list)) continue;
      ranked.add(list);
      const recent = history(list);
      const scores = new Map();
      recent.forEach((topic, index) => {
        scores.set(topic, (scores.get(topic) || 0) + index + 1);
      });
      const rows = topics(list);
      // Stabil sortering behåller serverns ordning vid lika poäng.
      rows.sort((a, b) => (scores.get(b.dataset.topic) || 0) - (scores.get(a.dataset.topic) || 0));
      for (const [index, row] of rows.entries()) {
        const item = row.closest("li");
        item.hidden = index >= QUESTION_SUGGESTION_LIMIT;
        item.parentElement.append(item);
      }
    }
  };
  const questionTopic = (list, message) => {
    const normalize = value => value.normalize("NFC").toLocaleLowerCase("sv").trim().replace(/\s+/g, " ");
    const input = normalize(message);
    const rows = topics(list);
    const exact = rows.find(row => normalize(row.dataset.suggest) === input);
    if (exact) return exact.dataset.topic;
    let best;
    let strongest = 0;
    for (const row of rows) {
      const score = row.dataset.terms.split("|").reduce((total, term) =>
        input.includes(term) ? total + term.length : total, 0);
      if (score > strongest) {
        strongest = score;
        best = row.dataset.topic;
      }
    }
    return best;
  };
  const rememberTopic = form => {
    const list = form.querySelector(suggestionLists);
    if (!list || submitted.has(form)) return;
    submitted.add(form);
    const topic = questionTopic(list, form.querySelector("textarea").value);
    if (!topic) return;
    const recent = [...history(list), topic].slice(-QUESTION_HISTORY_LIMIT);
    try { localStorage.setItem(questionKey(list), JSON.stringify(recent)); } catch { /* startförslagen kvarstår */ }
  };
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
  const capitalContextInput = (workspace, id) =>
    workspace.querySelector(`input[name="ctx-${id}"]`);
  const updateCapitalContext = workspace => {
    for (const button of workspace.querySelectorAll("[data-capital-context]")) {
      const active = capitalContextInput(workspace, button.dataset.capitalContext).checked;
      button.setAttribute("aria-pressed", String(active));
      button.textContent = active ? "I samtalets kontext" : "Ta med i samtalet";
    }
  };
  const scrollCapitalChat = () => {
    const thread = document.querySelector(".capital-lakebase .sidechat__thread");
    if (thread) thread.scrollTop = thread.scrollHeight;
  };
  try { show(stored()); } catch { /* utan lagring gäller sidans eget utgångsläge */ }
  rankSuggestions();
  scrollCapitalChat();
  document.addEventListener("htmx:afterSettle", () => {
    try { show(stored()); } catch { /* som ovan */ }
    rankSuggestions();
    scrollCapitalChat();
  });
  document.addEventListener("change", event => {
    const chip = event.target.closest("[data-capital-context-chip] input");
    if (!chip) return;
    const workspace = chip.closest(".capital-lakebase");
    workspace.querySelector(`[data-capital-context="${chip.name.slice(4)}"]`).focus({preventScroll: true});
    updateCapitalContext(workspace);
  });
  document.addEventListener("click", event => {
    const contextButton = event.target.closest("[data-capital-context]");
    if (contextButton) {
      const workspace = contextButton.closest(".capital-lakebase");
      const input = capitalContextInput(workspace, contextButton.dataset.capitalContext);
      input.checked = !input.checked;
      if (input.checked && host()?.classList.contains("is-closed")) {
        show(false);
        try { localStorage.setItem(key(host()), "0"); } catch { /* valet gäller i vyn */ }
      }
      updateCapitalContext(workspace);
      return;
    }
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
    const scope = suggestion.closest("[data-dialogue-composer]") || document;
    const field = scope.querySelector(scope === document ? "[data-dialogue-composer] textarea" : "textarea");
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
    rememberTopic(form);
    const send = form.querySelector("button[type=submit]");
    if (send) send.disabled = true;
  });
})();
