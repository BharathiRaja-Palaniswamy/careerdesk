/* The resume chat, on the Profile screen.

   1. You type what to change.             POST /api/profile/chat  -> a reply and the proposed changes
      With Claude on, plain requests work; every change Claude proposes is checked by code first.
      The line under the title shows whether Claude is on, and this month's spending against your cap
      (GET /api/claude).
   2. The changes are listed in plain words, with Apply and Discard. Nothing is saved yet.
   3. Apply saves them as a new version.   POST /api/profile/apply -> the version's number

   Text is always set as text, never HTML. */

(() => {
  const { el } = CD;
  const log = document.getElementById("chat-log");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");

  const status = document.getElementById("claude-status");

  async function showStatus() {
    try {
      const claude = await CD.json("/api/claude");
      status.textContent = claude.on
        ? `Claude ${claude.model.replace("claude-", "").replace(/-(\d)-(\d)/, " $1.$2")} · $${claude.spent.toFixed(2)} of $${claude.cap.toFixed(2)} this month`
        : "Claude is off: fixed commands only. Add ANTHROPIC_API_KEY to .env to turn it on.";
      input.placeholder = claude.on ? "e.g. make my AI summary lead with agents" : 'e.g. move "insights agent" to top';
    } catch {
      status.textContent = "";
    }
  }

  function say(who, text) {
    log.append(el("p", `bubble ${who}`, text));
    log.scrollTop = log.scrollHeight;
  }

  async function post(url, body) {
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "That didn't work. Try again.");
    return data;
  }

  /** The proposed changes, with Apply and Discard. Applying saves a version named after your message. */
  function proposal(found, message) {
    const box = el("div", "proposal");
    const list = el("ul");
    found.changes.forEach((c) => list.append(el("li", "", c)));
    const actions = el("div", "actions");
    const applyButton = el("button", "btn", "Apply");
    const discard = el("button", "btn quiet", "Discard");
    [applyButton, discard].forEach((b) => { b.type = "button"; });
    applyButton.addEventListener("click", async () => {
      applyButton.disabled = discard.disabled = true;
      try {
        const saved = await post("/api/profile/apply", { edits: found.edits, note: message.slice(0, 200) });
        box.replaceChildren(el("p", "", `Saved as version ${saved.number}.`));
        CD.profile.view(null);
        CD.history.refresh();
      } catch (failed) {
        box.replaceChildren(el("p", "", failed.message));
      }
    });
    discard.addEventListener("click", () => box.replaceChildren(el("p", "muted", "Discarded. Nothing changed.")));
    actions.append(applyButton, discard);
    box.append(list, actions);
    log.append(box);
    log.scrollTop = log.scrollHeight;
  }

  async function send(message) {
    say("me", message);
    input.value = "";
    try {
      const found = await post("/api/profile/chat", { message });
      say("them", found.reply);
      if (found.edits.length) proposal(found, message);
      showStatus();  // the spending may have changed
    } catch (failed) {
      say("them", failed.message);
    }
  }

  showStatus();

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (input.value.trim()) send(input.value.trim());
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
})();
