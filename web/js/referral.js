/* The assistant's referral skill: a guided chat. Paste a job post (from LinkedIn), name someone you
   know there, and get a referral request to send yourself. The assistant's panel is assistant.js.

     1. paste the post (its link on a line of its own, if you have it)   POST /api/referral/read
     2. check the role and company it read, and fix them if needed
     3. who you know there, and how you know them
     4. two drafts to edit and copy: a 300-character connection note    POST /api/referral/draft
        and a longer message; "Add to Applications" puts the job in Applications with this person saved

   CareerDesk never opens LinkedIn and never sends a message: you copy the draft and send it.
   Everything pasted is shown as text, never HTML. */

(() => {
  const { el, state } = CD;
  const log = document.getElementById("referral-log");
  const choices = document.getElementById("referral-choices");
  const form = document.getElementById("referral-form");
  const input = document.getElementById("referral-input");
  const RELATIONS = { worked: "Worked together", studied: "Studied together", met: "Met at an event",
                      friend: "Friend", cold: "Haven't met yet" };
  const NOTE_LIMIT = 300;
  let step = "post";
  let job = null;  // what /read returned, with your corrections
  let person = {};

  function say(who, text) {
    log.append(el("p", `bubble ${who}`, text));
    log.scrollTop = log.scrollHeight;
  }

  function offer(options) {
    choices.replaceChildren(...options.map(([label, act]) => {
      const chip = el("button", "chip", label);
      chip.type = "button";
      chip.addEventListener("click", () => { choices.replaceChildren(); act(); });
      return chip;
    }));
  }

  async function post(url, body) {
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That didn't work. Try again.");
    return data;
  }

  function start() {
    step = "post";
    job = null;
    person = {};
    choices.replaceChildren();
    say("them", "Hi! I can draft a referral request for you. Paste a job link from a company's job page "
      + "(Greenhouse, Lever or Ashby), or the whole text of a LinkedIn post. Then tell me who you know there.");
    input.placeholder = "Paste the job post here";
  }

  /** The role and company as read, in fields you can correct, then Continue. */
  function confirmCard() {
    const box = el("div", "proposal");
    const role = el("input");
    const company = el("input");
    role.value = job.role;
    company.value = job.company;
    role.setAttribute("aria-label", "Role");
    company.setAttribute("aria-label", "Company");
    const go = el("button", "btn", "Continue");
    go.type = "button";
    go.addEventListener("click", () => {
      job.role = role.value.trim();
      job.company = company.value.trim();
      if (!job.role || !job.company) return;
      role.disabled = company.disabled = go.disabled = true;
      askWho();
    });
    box.append(el("p", "label", "Role"), role, el("p", "label", "Company"), company, go);
    log.append(box);
    log.scrollTop = log.scrollHeight;
  }

  /** Who you'll ask for the referral. Not knowing anyone yet is fine: ReachPeople helps find someone. */
  function askWho(again) {
    step = "name";
    say("them", again ? `Who else at ${job.company} could you ask? Type their name.`
      : `Next: who will you ask to refer you? If you know someone who works at ${job.company} `
        + "(a former colleague, a friend, someone from your school), type their name, for example Priya Shah. "
        + "I'll write the message to them.");
    input.placeholder = "Their name, e.g. Priya Shah";
    input.focus();
    offer([["I don't know anyone there yet", findPeople]]);
  }

  /** No one yet: open ReachPeople for this job (who to look for, your warm paths, LinkedIn searches you open). */
  function findPeople() {
    say("me", "I don't know anyone there yet");
    say("them", "Let's find someone. I've opened ReachPeople: it suggests who to look for at "
      + `${job.company} and people who share a past company or school with you, as LinkedIn searches you open yourself. `
      + "When you find someone, come back and type their name here.");
    CD.reach({ id: `pasted-${job.company}`, role: job.role, company: job.company, track: job.track });
    offer([["I don't know anyone there yet", findPeople]]);
  }

  async function readPost(text) {
    const lines = text.split("\n");
    const url = (lines.find((l) => /^https:\/\/\S+$/.test(l.trim())) || "").trim();
    const rest = lines.filter((l) => l.trim() !== url).join("\n").trim();
    const body = rest || url;  // just a link: the server reads it if it's a job board it may read
    say("me", rest ? `${rest.split("\n")[0]} …` : url);
    try {
      job = { ...(await post("/api/referral/read", { text: body, url })), text: body };
    } catch (failed) {
      say("them", failed.message);
      return;
    }
    const fit = `Fit ${job.score}/100: ${job.why.join("; ")}.`;
    const gaps = job.gaps.length ? ` Gaps: ${job.gaps.join("; ")}.` : "";
    const kind = job.yours ? "" : " It isn't one of your three tracks, but I can still draft for it.";
    say("them", `${job.role} at ${job.company}. ${fit}${gaps}${kind} Check the role and company:`);
    step = "confirm";
    confirmCard();
  }

  function askRelation() {
    const first = person.name.split(" ")[0];
    say("them", `How do you know ${first}?`);
    offer(Object.entries(RELATIONS).map(([key, label]) => [label, () => {
      say("me", label);
      person.relation = key;
      if (key === "friend" || key === "cold") return makeDrafts();
      step = "where";
      say("them", key === "met" ? "Where did you meet? (or Skip)" : "Where? For example Northwind (or Skip)");
      input.placeholder = "Where (optional)";
      offer([["Skip", () => { person.where = ""; makeDrafts(); }]]);
    }]));
  }

  function draftBox(label, text, limit) {
    const box = el("div", "draft");
    const area = el("textarea");
    area.rows = limit ? 4 : 10;
    area.value = text;
    if (limit) area.maxLength = limit;
    const count = el("span", "muted");
    const fit = () => { count.textContent = limit ? `${area.value.length} / ${limit}` : `${area.value.length} characters`; };
    area.addEventListener("input", fit);
    fit();
    const copy = el("button", "btn ghost", "Copy");
    copy.type = "button";
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(area.value); copy.textContent = "Copied"; } catch { copy.textContent = "Select and copy"; }
    });
    const row = el("div", "actions");
    row.append(copy, count);
    box.append(el("p", "label", label), area, row);
    return box;
  }

  /** The job, as a card the Jobs and Review screens can show, queued for the review agent, with this person saved. */
  function addToApplications() {
    const id = `pasted-${Date.now()}`;
    state.jobs.push({
      id, company: job.company, role: job.role, track: job.track, level: "senior", location: job.location || "",
      setup: "", posted_days: 0, seen_on: ["LinkedIn (pasted)"], fit: job.score >= 80 ? "strong" : "stretch",
      score: job.score, similar: 0, folded: false, pay: "", skip_reason: "", why: job.why, gaps: job.gaps, url: job.url,
      description: job.text,  // so Apply can tailor the resume to it
      company_score: 50, company_why: [], rank: job.score, h1b_filings: null, h1b_median: null, warn: null,
    });
    CD.prepareNow(state.jobs[state.jobs.length - 1]);
    state.contacts[id] = [{ name: person.name, how: RELATIONS[person.relation].toLowerCase(), when: "today" }];
    CD.changed();
    say("them", `Added to Applications: ${job.role} at ${job.company}, with ${person.name} saved as your contact.`);
  }

  async function makeDrafts() {
    step = "done";
    input.placeholder = "";
    try {
      const made = await post("/api/referral/draft", { track: job.track, role: job.role, company: job.company,
        name: person.name, relation: person.relation, where: person.where || "" });
      say("them", "Here are two drafts. Edit them, copy one, and send it yourself on LinkedIn.");
      const box = el("div", "drafts");
      box.append(draftBox("Connection note (if you're not connected yet)", made.note, NOTE_LIMIT),
        draftBox("Message (if you're already connected)", made.message, 0));
      log.append(box);
      log.scrollTop = log.scrollHeight;
      offer([["Add to Applications", addToApplications],
             ["Someone else at this company", () => { person = {}; askWho(true); }],
             ["Start over", start]]);
    } catch (failed) {
      say("them", failed.message);
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    if (step === "post") readPost(text);
    else if (step === "name") { choices.replaceChildren(); say("me", text); person.name = text.slice(0, 80); step = "relation"; askRelation(); }
    else if (step === "where") { say("me", text); choices.replaceChildren(); person.where = text.slice(0, 80); makeDrafts(); }
  });

  start();
})();
