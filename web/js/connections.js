/* Your LinkedIn connections, under the Applications board: import LinkedIn's own Connections.csv.
   The file is read in this page and its text sent to POST /api/connections; it stays on your computer.
   GET /api/connections says how many are imported. */

(() => {
  const { json } = CD;
  const file = document.getElementById("connections-file");
  const count = document.getElementById("connections-count");
  const saved = document.getElementById("connections-saved");

  async function showCount() {
    try {
      const { imported } = await json("/api/connections");
      count.textContent = imported ? `· ${imported.toLocaleString()} imported` : "· none imported yet";
    } catch {
      count.textContent = "";
    }
  }

  file.addEventListener("change", async () => {
    const chosen = file.files[0];
    if (!chosen) return;
    saved.textContent = "Importing…";
    const response = await fetch("/api/connections", { method: "POST", headers: { "Content-Type": "application/json" },
                                                        body: JSON.stringify({ csv: await chosen.text() }) });
    const data = await response.json();
    saved.textContent = response.ok ? `Imported ${data.imported.toLocaleString()} connections.` : data.detail;
    file.value = "";
    showCount();
  });

  showCount();
})();
