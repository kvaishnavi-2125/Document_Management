from __future__ import annotations

from fastapi.responses import HTMLResponse


DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>DocVault Dashboard</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f6f7f9;
      --panel: #ffffff;
      --text: #17202a;
      --muted: #697586;
      --line: #d9dee7;
      --accent: #146c94;
      --accent-dark: #0f4f6d;
      --green: #18864b;
      --yellow: #a66f00;
      --red: #b42318;
      --shadow: 0 12px 30px rgba(17, 24, 39, 0.08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
      background: var(--bg);
      color: var(--text);
    }
    header {
      background: #102331;
      color: #fff;
      padding: 18px 28px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    h1 { margin: 0; font-size: 22px; font-weight: 700; letter-spacing: 0; }
    .subtitle { margin-top: 3px; color: #b8c7d4; font-size: 13px; }
    .auth {
      display: flex;
      align-items: center;
      gap: 8px;
      min-width: 360px;
    }
    input, button, select {
      font: inherit;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 9px 10px;
      min-height: 38px;
    }
    input { width: 100%; }
    button {
      border-color: var(--accent);
      background: var(--accent);
      color: #fff;
      cursor: pointer;
      font-weight: 600;
      white-space: nowrap;
    }
    button.secondary {
      background: #fff;
      color: var(--accent-dark);
      border-color: #b9c8d4;
    }
    main {
      padding: 24px 28px 36px;
      max-width: 1320px;
      margin: 0 auto;
    }
    .metrics {
      display: grid;
      grid-template-columns: repeat(4, minmax(150px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }
    .metric, .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
    }
    .metric { padding: 16px; }
    .metric .label { color: var(--muted); font-size: 13px; }
    .metric .value { margin-top: 8px; font-size: 30px; font-weight: 750; }
    .grid {
      display: grid;
      grid-template-columns: 1.2fr 0.8fr;
      gap: 16px;
      align-items: start;
    }
    .panel { padding: 16px; margin-bottom: 16px; }
    .panel h2 {
      margin: 0 0 12px;
      font-size: 16px;
    }
    .search-row {
      display: grid;
      grid-template-columns: 1fr auto auto;
      gap: 8px;
      margin-bottom: 12px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }
    th, td {
      border-bottom: 1px solid var(--line);
      padding: 10px 8px;
      text-align: left;
      vertical-align: top;
    }
    th { color: var(--muted); font-weight: 650; background: #fbfcfd; }
    .pill {
      display: inline-flex;
      align-items: center;
      border-radius: 999px;
      padding: 3px 8px;
      font-size: 12px;
      font-weight: 650;
      background: #eef2f6;
      color: #364152;
    }
    .GREEN { background: #dcfae6; color: var(--green); }
    .YELLOW { background: #fef0c7; color: var(--yellow); }
    .RED { background: #fee4e2; color: var(--red); }
    .muted { color: var(--muted); }
    .events {
      max-height: 220px;
      overflow: auto;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #fbfcfd;
      padding: 8px;
      font-family: Consolas, "Courier New", monospace;
      font-size: 12px;
    }
    .event-line { padding: 4px 0; border-bottom: 1px solid #edf0f4; }
    .empty {
      padding: 18px;
      text-align: center;
      color: var(--muted);
      border: 1px dashed var(--line);
      border-radius: 8px;
      background: #fbfcfd;
    }
    @media (max-width: 900px) {
      header { flex-direction: column; align-items: stretch; }
      .auth { min-width: 0; }
      .metrics, .grid { grid-template-columns: 1fr; }
      .search-row { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>DocVault</h1>
      <div class="subtitle">Local document intelligence dashboard</div>
    </div>
    <div class="auth">
      <input id="token" type="password" placeholder="API token" value="change-me-local-token" />
      <button id="saveToken">Connect</button>
    </div>
  </header>
  <main>
    <section class="metrics">
      <div class="metric"><div class="label">Documents</div><div class="value" id="documentsCount">-</div></div>
      <div class="metric"><div class="label">Review Items</div><div class="value" id="reviewCount">-</div></div>
      <div class="metric"><div class="label">Jobs Done</div><div class="value" id="jobsDone">-</div></div>
      <div class="metric"><div class="label">System</div><div class="value" id="systemState">-</div></div>
    </section>
    <section class="grid">
      <div>
        <div class="panel">
          <h2>Search Documents</h2>
          <div class="search-row">
            <input id="query" placeholder="Search OCR text, filename, fields..." value="certificate" />
            <button id="searchBtn">Search</button>
            <button class="secondary" id="refreshBtn">Refresh</button>
          </div>
          <div id="searchResults"></div>
        </div>
        <div class="panel">
          <h2>Documents</h2>
          <div id="documentsTable"></div>
        </div>
      </div>
      <div>
        <div class="panel">
          <h2>Google Drive</h2>
          <div id="driveStatusLine" class="muted" style="margin-bottom:10px;">Checking Drive status...</div>
          <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:10px;">
            <button id="driveConnectBtn">Connect Drive</button>
            <button class="secondary" id="driveSyncBtn">Sync Drive Now</button>
          </div>
          <div style="display:flex; gap:8px; margin-bottom:10px;">
            <input id="driveFolderInput" placeholder="Paste Google Drive folder URL or ID..." />
            <button class="secondary" id="driveAddBtn">Add Folder</button>
          </div>
          <div id="driveSourcesList"></div>
        </div>
        <div class="panel">
          <h2>Review Queue</h2>
          <div id="reviewList"></div>
        </div>
        <div class="panel">
          <h2>Live Events</h2>
          <div class="events" id="events"></div>
        </div>
      </div>
    </section>
  </main>
  <script>
    const tokenInput = document.getElementById("token");
    const urlParamToken = new URLSearchParams(window.location.search).get("token");
    if (urlParamToken) {
      tokenInput.value = urlParamToken;
      localStorage.setItem("docvaultToken", urlParamToken);
    } else {
      const saved = localStorage.getItem("docvaultToken");
      tokenInput.value = saved || "dev-local-token";
    }

    function token() { return tokenInput.value.trim(); }
    function headers() { return {"X-API-Token": token()}; }
    function text(value) { return value === null || value === undefined || value === "" ? "-" : String(value); }
    function pill(value) { return `<span class="pill ${text(value)}">${text(value)}</span>`; }

    async function api(path, options = {}) {
      const res = await fetch(path, {
        ...options,
        headers: { ...headers(), ...(options.headers || {}) },
      });
      if (!res.ok) {
        let msg = `${res.status} ${res.statusText}`;
        try {
          const err = await res.json();
          if (err && err.detail) msg = err.detail;
        } catch (_) {}
        throw new Error(msg);
      }
      return res.json();
    }

    async function loadDriveStatus() {
      const line = document.getElementById("driveStatusLine");
      const list = document.getElementById("driveSourcesList");
      try {
        const d = await api("/api/drive/status");
        const stateText = d.connected ? "Connected" : (d.configured ? "Ready to connect" : "Credentials missing");
        line.innerHTML = `Status: <strong>${stateText}</strong>`;
        const sources = d.sources || [];
        if (!sources.length) {
          list.innerHTML = `<div class="empty">No Google Drive folders added yet.</div>`;
          return;
        }
        list.innerHTML = sources.map(s => `
          <div style="border-top:1px solid var(--line); padding:8px 0; font-size:12.5px;">
            <div><strong>${text(s.name)}</strong> · <span class="muted">${text(s.sync_status || "idle")}</span></div>
            <div class="muted">Seen: ${s.files_seen || 0} · Downloaded: ${s.files_downloaded || 0}${s.last_error ? " · Error: " + text(s.last_error) : ""}</div>
          </div>
        `).join("");
      } catch (err) {
        line.textContent = `Drive unavailable: ${err.message}`;
      }
    }

    async function connectDrive() {
      const btn = document.getElementById("driveConnectBtn");
      btn.disabled = true;
      btn.textContent = "Connecting...";
      try {
        await api("/api/drive/connect", { method: "POST", headers: {"Content-Type": "application/json"}, body: "{}" });
        await loadDriveStatus();
      } catch (err) {
        alert("Google Drive connect failed: " + err.message);
      } finally {
        btn.disabled = false;
        btn.textContent = "Connect Drive";
      }
    }

    async function syncDriveNow() {
      const btn = document.getElementById("driveSyncBtn");
      btn.disabled = true;
      btn.textContent = "Syncing...";
      try {
        await api("/api/drive/sync", { method: "POST" });
        await Promise.allSettled([loadDriveStatus(), loadDocuments(), loadReview()]);
      } catch (err) {
        alert("Google Drive sync failed: " + err.message);
      } finally {
        btn.disabled = false;
        btn.textContent = "Sync Drive Now";
      }
    }

    async function addDriveFolder() {
      const input = document.getElementById("driveFolderInput");
      const folder = input.value.trim();
      if (!folder) return;
      try {
        await api("/api/drive/sources", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({ folder, recursive: true, writeback_enabled: false }),
        });
        input.value = "";
        await loadDriveStatus();
      } catch (err) {
        alert("Could not add Drive folder: " + err.message);
      }
    }

    async function loadStatus() {
      try {
        const data = await api("/api/status");
        document.getElementById("documentsCount").textContent = data.documents;
        document.getElementById("reviewCount").textContent = data.review_items;
        document.getElementById("jobsDone").textContent = (data.jobs && data.jobs.done) || 0;
        document.getElementById("systemState").textContent = data.ok ? "OK" : "Issue";
      } catch (err) {
        document.getElementById("systemState").textContent = "Auth";
      }
    }

    async function loadDocuments() {
      const data = await api("/api/documents");
      const docs = data.documents || [];
      if (!docs.length) {
        document.getElementById("documentsTable").innerHTML = `<div class="empty">No processed documents yet.</div>`;
        return;
      }
      document.getElementById("documentsTable").innerHTML = table(
        ["File", "Type", "Decision", "Status", "Confidence"],
        docs.map(d => [
          text(d.current_filename),
          text(d.document_type),
          pill(d.decision),
          text(d.status),
          Number(d.classification_confidence || 0).toFixed(2)
        ])
      );
    }

    async function loadReview() {
      const data = await api("/api/review");
      const items = data.items || [];
      if (!items.length) {
        document.getElementById("reviewList").innerHTML = `<div class="empty">No documents need review.</div>`;
        return;
      }
      document.getElementById("reviewList").innerHTML = items.map(item => `
        <div style="border-bottom:1px solid var(--line); padding:10px 0;">
          <div><strong>${text(item.current_filename)}</strong></div>
          <div class="muted">${text(item.document_type)} · ${pill(item.decision)} · ${Number(item.classification_confidence || 0).toFixed(2)}</div>
          <div class="muted" style="margin-top:6px;">${text(item.ocr_preview).slice(0, 160)}</div>
        </div>
      `).join("");
    }

    async function runSearch() {
      const q = encodeURIComponent(document.getElementById("query").value.trim());
      const data = await api(`/api/search?q=${q}`);
      const rows = data.results || [];
      if (!rows.length) {
        document.getElementById("searchResults").innerHTML = `<div class="empty">No search results.</div>`;
        return;
      }
      document.getElementById("searchResults").innerHTML = table(
        ["File", "Type", "Decision", "Snippet"],
        rows.map(d => [text(d.current_filename), text(d.document_type), pill(d.decision), text(d.snippet).slice(0, 180)])
      );
    }

    function table(headers, rows) {
      return `<table><thead><tr>${headers.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${
        rows.map(row => `<tr>${row.map(cell => `<td>${cell}</td>`).join("")}</tr>`).join("")
      }</tbody></table>`;
    }

    function connectEvents() {
      const box = document.getElementById("events");
      box.innerHTML = "";
      try {
        const source = new EventSource(`/api/events?token=${encodeURIComponent(token())}`);
        source.onmessage = event => addEvent("message", event.data);
        source.addEventListener("heartbeat", () => addEvent("heartbeat", "{}"));
        ["document_detected", "processing_started", "ocr_completed", "classified", "document_moved", "review_required", "processing_failed"].forEach(name => {
          source.addEventListener(name, event => addEvent(name, event.data));
        });
        source.onerror = () => addEvent("events", "connection waiting or unauthorized");
      } catch (err) {
        addEvent("events", err.message);
      }
    }

    function addEvent(name, data) {
      const box = document.getElementById("events");
      const line = document.createElement("div");
      line.className = "event-line";
      line.textContent = `${new Date().toLocaleTimeString()} ${name} ${data}`;
      box.prepend(line);
    }

    async function refreshAll() {
      await loadStatus();
      await Promise.allSettled([loadDocuments(), loadReview(), runSearch(), loadDriveStatus()]);
    }

    document.getElementById("saveToken").addEventListener("click", () => {
      localStorage.setItem("docvaultToken", token());
      refreshAll();
      connectEvents();
    });
    document.getElementById("searchBtn").addEventListener("click", runSearch);
    document.getElementById("refreshBtn").addEventListener("click", refreshAll);
    document.getElementById("driveConnectBtn").addEventListener("click", connectDrive);
    document.getElementById("driveSyncBtn").addEventListener("click", syncDriveNow);
    document.getElementById("driveAddBtn").addEventListener("click", addDriveFolder);
    refreshAll();
    connectEvents();
    setInterval(loadStatus, 5000);
  </script>
</body>
</html>
"""


def dashboard_response() -> HTMLResponse:
    try:
        from docvault.agent.core.database import get_connection
        with get_connection() as conn:
            docs = conn.execute(
                "SELECT * FROM documents ORDER BY COALESCE(processed_at, modified_at, created_at) DESC LIMIT 20"
            ).fetchall()
            review = conn.execute(
                "SELECT * FROM documents WHERE status='needs_review' OR decision IN ('RED', 'YELLOW') LIMIT 10"
            ).fetchall()
            doc_count = conn.execute("SELECT COUNT(*) AS count FROM documents").fetchone()["count"]
            review_count = len(review)

        html = DASHBOARD_HTML
        html = html.replace('<div class="value" id="documentsCount">-</div>', f'<div class="value" id="documentsCount">{doc_count}</div>')
        html = html.replace('<div class="value" id="reviewCount">-</div>', f'<div class="value" id="reviewCount">{review_count}</div>')
        html = html.replace('<div class="value" id="jobsDone">-</div>', '<div class="value" id="jobsDone">0</div>')
        html = html.replace('<div class="value" id="systemState">-</div>', '<div class="value" id="systemState">OK</div>')

        # Pre-render table rows
        rows_html = "".join(
            f"<tr><td>{d['current_filename']}</td><td>{d['document_type'] or 'other'}</td><td><span class='pill {d['decision'] or 'GREEN'}'>{d['decision'] or 'GREEN'}</span></td><td>{d['status']}</td><td>{float(d['classification_confidence'] or 0):.2f}</td></tr>"
            for d in docs
        )
        table_html = f"<table><thead><tr><th>File</th><th>Type</th><th>Decision</th><th>Status</th><th>Confidence</th></tr></thead><tbody>{rows_html}</tbody></table>"
        html = html.replace('<div id="documentsTable"></div>', f'<div id="documentsTable">{table_html}</div>')

        # Pre-render review items
        review_cards = "".join(
            f"<div class='review-card'><div><strong>{r['current_filename']}</strong></div><div class='muted'>{r['document_type']} · <span class='pill {r['decision']}'>{r['decision']}</span> · {float(r['classification_confidence'] or 0):.2f}</div><div class='muted' style='margin-top:6px;'>{(r['ocr_preview'] or '')[:160]}</div></div>"
            for r in review
        )
        html = html.replace('<div id="reviewList"></div>', f'<div id="reviewList">{review_cards}</div>')

        return HTMLResponse(html)
    except Exception:
        return HTMLResponse(DASHBOARD_HTML)
