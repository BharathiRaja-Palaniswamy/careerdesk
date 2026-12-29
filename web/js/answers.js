/* Your answer bank, under the Applications board: the answers application forms ask for.
   GET /api/answers fills the form; Save sends it back (PUT /api/answers). Stored only on your computer. */

(() => {
  const { el, json } = CD;
  const form = document.getElementById("answers-form");
  const saved = document.getElementById("answers-saved");
  const FIELDS = [
    ["first_name", "First name"], ["last_name", "Last name"], ["email", "Email"], ["phone", "Phone"],
    ["city", "City"], ["country", "Country"], ["current_company", "Current company"],
    ["how_heard", "How you heard about jobs (e.g. Company website)"], ["linkedin", "LinkedIn profile link"], ["github", "GitHub"], ["website", "Website"],
    ["authorized_to_work", "Authorized to work in the US? (Yes / No)"],
    ["needs_sponsorship", "Need visa sponsorship, now or later? (Yes / No)"],
    // Voluntary self-identification: optional; leave blank to answer on each form yourself.
    ["gender", "Gender (optional)"], ["transgender", "Transgender experience (optional)"],
    ["orientation", "Sexual orientation (optional)"], ["disability", "Disability (optional)"],
    ["veteran", "Veteran (optional)"], ["ethnicity", "Ethnicity (optional)"],
  ];

  async function load() {
    try {
      const answers = await json("/api/answers");
      form.querySelector(".answer-fields").replaceChildren(...FIELDS.map(([key, label]) => {
        const row = el("label", "answer-field");
        const input = el("input");
        input.name = key;
        input.value = answers[key] || "";
        input.maxLength = 300;
        row.append(el("span", "", label), input);
        return row;
      }));
    } catch (failed) {
      saved.textContent = failed.message;
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const body = Object.fromEntries(FIELDS.map(([key]) => [key, form.elements[key].value.trim()]));
    const response = await fetch("/api/answers", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    saved.textContent = response.ok ? "Saved." : "Couldn't save. Try again.";
  });

  load();
})();
