/**
 * assistant.js — Civic Planner AI
 * -------------------------------------------------------------
 * Floating AI planning assistant chat widget.
 * -------------------------------------------------------------
 */
(function () {
  "use strict";

  const fab = document.getElementById("assistantFab");
  const panel = document.getElementById("assistantPanel");
  const body = document.getElementById("assistantBody");
  const input = document.getElementById("assistantInput");
  const sendBtn = document.getElementById("assistantSend");
  const closeBtn = document.getElementById("assistantClose");
  const chips = document.getElementById("chatSuggestions");

  let greeted = false;

  function addBubble(text, who) {
    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${who}`;
    bubble.textContent = text;
    body.appendChild(bubble);
    body.scrollTop = body.scrollHeight;
    return bubble;
  }

  function addTyping() {
    const bubble = document.createElement("div");
    bubble.className = "chat-bubble bot";
    bubble.innerHTML = `<div class="typing-dots"><span></span><span></span><span></span></div>`;
    body.appendChild(bubble);
    body.scrollTop = body.scrollHeight;
    return bubble;
  }

  async function ask(question) {
    addBubble(question, "user");
    input.value = "";
    const typing = addTyping();
    const answer = await window.CivicAPI.assistantQuery(question);
    typing.remove();
    addBubble(answer, "bot");
  }

  function open() {
    panel.classList.add("open");
    if (!greeted) {
      greeted = true;
      addBubble("Hi, I'm your planning assistant. Ask me about any proposal — suitability scores, risk, rejections, or approvals.", "bot");
    }
  }

  function close() {
    panel.classList.remove("open");
  }

  fab.addEventListener("click", () => {
    panel.classList.contains("open") ? close() : open();
  });
  closeBtn.addEventListener("click", close);

  sendBtn.addEventListener("click", () => {
    const q = input.value.trim();
    if (q) ask(q);
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const q = input.value.trim();
      if (q) ask(q);
    }
  });

  chips.querySelectorAll(".chat-chip").forEach((chip) => {
    chip.addEventListener("click", () => ask(chip.dataset.q));
  });
})();
