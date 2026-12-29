/* The CareerDesk assistant's panel: a chat button at the bottom right of every screen.
   It opens and closes the chat; what the chat can do lives in its skills (referral.js for now).
   The conversation stays as it is while you move between screens. Escape closes it. */

(() => {
  const panel = document.getElementById("assistant");
  const launcher = document.getElementById("assistant-open");
  const input = document.getElementById("referral-input");

  function open(show) {
    panel.hidden = !show;
    launcher.hidden = show;
    if (show) input.focus();
    else launcher.focus();
  }

  launcher.addEventListener("click", () => open(true));
  document.getElementById("assistant-close").addEventListener("click", () => open(false));
  panel.addEventListener("keydown", (event) => { if (event.key === "Escape") open(false); });
})();
