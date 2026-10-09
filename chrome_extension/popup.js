const MAX_PAGE_TEXT_LENGTH = 250_000;
const backendInput = document.querySelector("#backend");
const tokenInput = document.querySelector("#token");
const folderInput = document.querySelector("#folder");
const titleElement = document.querySelector("#page-title");
const statusElement = document.querySelector("#status");
const driveConnectionElement = document.querySelector("#drive-connection");
const sourcesElement = document.querySelector("#sources");
const reviewElement = document.querySelector("#review-items");
const clipButton = document.querySelector("#clip");
const saveSettingsButton = document.querySelector("#save-settings");
const addReadOnlyButton = document.querySelector("#add-readonly");
const addOrganizeButton = document.querySelector("#add-organize");
const approvalCheckbox = document.querySelector("#approve-writeback");
const documentTypeSettingSelect = document.querySelector("#custom-document-type");
const filenameTemplateInput = document.querySelector("#filename-template");
const customKeywordsInput = document.querySelector("#custom-keywords");
const saveDocumentSettingsButton = document.querySelector("#save-document-settings");

let documentTypes = [];
let documentSettingsByType = {};

function showStatus(message, kind = "") {
  statusElement.textContent = message;
  statusElement.dataset.kind = kind;
}

function normalizedBackend() {
  const value = backendInput.value.trim().replace(/\/+$/, "");
  let url;
  try {
    url = new URL(value);
  } catch {
    throw new Error("Enter a valid local DocVault API address.");
  }
  if (
    url.protocol !== "http:" ||
    !["127.0.0.1", "localhost", "[::1]"].includes(url.hostname)
  ) {
    throw new Error("For safety, the extension connects only to DocVault on this computer.");
  }
  return url.origin;
}

async function saveSettings() {
  const backend = normalizedBackend();
  const token = tokenInput.value.trim();
  if (!token) {
    throw new Error("Enter your DocVault API token.");
  }
  await chrome.storage.local.set({ backend, token });
  return { backend, token };
}

async function api(path, options = {}) {
  const { backend, token } = await saveSettings();
  const response = await fetch(`${backend}${path}`, {
    ...options,
    headers: {
      "X-API-Token": token,
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(result.detail || `DocVault returned HTTP ${response.status}.`);
  }
  return result;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function actionButton(label, className, action) {
  const button = el("button", className, label);
  button.type = "button";
  button.addEventListener("click", action);
  return button;
}

function statusLabel(value) {
  return String(value || "unknown").replaceAll("_", " ");
}

function reviewStatus(action, result, filename) {
  const writeback = result.drive_writeback;
  if (!writeback) {
    return `${action} ${filename} in DocVault. This source is read-only, so Drive was not changed.`;
  }
  if (writeback.status === "failed") {
    return `${action} ${filename}, but Drive write-back failed: ${writeback.error || "retry from DocVault"}`;
  }
  return `${action} ${filename}; Drive organization is ${statusLabel(writeback.status)}.`;
}

function renderSources(sources) {
  sourcesElement.replaceChildren();
  if (!sources.length) {
    sourcesElement.append(el("p", "muted", "No Drive folders registered yet."));
    return;
  }
  for (const source of sources) {
    const card = el("article", "card");
    card.append(el("strong", "", source.name || source.folder_id));
    card.append(el("p", "muted", `Sync: ${statusLabel(source.sync_status)} · ${source.sync_processed || 0}/${source.sync_total || 0}`));
    if (source.sync_current_file) {
      card.append(el("p", "muted", `Processing: ${source.sync_current_file}`));
    }
    card.append(el("p", "muted", source.writeback_enabled
      ? "Auto-organize approved: Drive files may be renamed and moved."
      : "Read-only import: Drive files will not be moved or renamed."));
    if (source.last_error) card.append(el("p", "error-text", source.last_error));
    for (const file of source.recent_files || []) {
      const classification = file.matched_document_type
        ? ` · ${file.matched_document_type} · ${file.matched_filename}`
        : "";
      const outcome = file.status === "duplicate"
        ? `Duplicate of ${file.matched_filename || "an existing library file"}${file.matched_document_type ? ` (${file.matched_document_type})` : ""}`
        : `${file.writeback_status === "complete"
          ? "Organized in Drive"
          : file.writeback_status === "failed"
            ? "Drive write-back failed; retained for retry"
            : statusLabel(file.status)}${classification}`;
      card.append(el("p", "file-result", `${file.name}: ${outcome}`));
    }
    sourcesElement.append(card);
  }
}

function renderReview(items) {
  reviewElement.replaceChildren();
  if (!items.length) {
    reviewElement.append(el("p", "muted", "No documents are waiting for review."));
    return;
  }
  for (const item of items) {
    const card = el("article", "card");
    card.append(el("strong", "", item.current_filename || `Document ${item.id}`));
    card.append(el("p", "muted", `Suggested: ${item.document_type || "unclassified"} · ${item.status}`));

    const typeLabel = el("label", "", "Document type");
    const typeSelect = document.createElement("select");
    for (const type of documentTypes) {
      const option = document.createElement("option");
      option.value = type;
      option.textContent = type;
      option.selected = type === item.document_type;
      typeSelect.append(option);
    }
    typeLabel.append(typeSelect);

    const filenameLabel = el("label", "", "Filename");
    const filenameInput = document.createElement("input");
    filenameInput.type = "text";
    filenameInput.value = item.proposed_filename || item.current_filename || "";
    filenameLabel.append(filenameInput);
    card.append(typeLabel, filenameLabel);

    card.append(actionButton("Save correction", "", async () => {
      await runAction(async () => {
        const correctedFilename = filenameInput.value.trim();
        if (!correctedFilename) throw new Error("Enter a filename before saving the correction.");
        const result = await api(`/api/review/${item.id}/correct`, {
          method: "POST",
          body: JSON.stringify({
            document_type: typeSelect.value,
            filename: correctedFilename,
          }),
        });
        showStatus(reviewStatus("Corrected", result, correctedFilename), result.drive_writeback?.status === "failed" ? "error" : "success");
        await refreshDriveData();
      });
    }));
    card.append(actionButton("Approve suggestion", "secondary", async () => {
      await runAction(async () => {
        const result = await api(`/api/review/${item.id}/approve`, { method: "POST" });
        showStatus(reviewStatus("Approved", result, item.current_filename), result.drive_writeback?.status === "failed" ? "error" : "success");
        await refreshDriveData();
      });
    }));
    reviewElement.append(card);
  }
}

function renderDocumentSettings(settings) {
  documentSettingsByType = Object.fromEntries(
    settings.map((item) => [item.document_type, item]),
  );
  const selected = documentTypeSettingSelect.value;
  documentTypeSettingSelect.replaceChildren();
  for (const type of documentTypes) {
    const option = el("option", "", type.replaceAll("_", " "));
    option.value = type;
    documentTypeSettingSelect.append(option);
  }
  if (documentTypes.includes(selected)) documentTypeSettingSelect.value = selected;
  loadSelectedDocumentSettings();
}

function loadSelectedDocumentSettings() {
  const settings = documentSettingsByType[documentTypeSettingSelect.value];
  filenameTemplateInput.value = settings?.filename_template || "";
  customKeywordsInput.value = (settings?.custom_keywords || []).join("\n");
}

async function refreshDriveData() {
  const [drive, review, types, preferences] = await Promise.all([
    api("/api/drive/status"),
    api("/api/review"),
    api("/api/email/types"),
    api("/api/drive/document-settings"),
  ]);
  documentTypes = types.document_types || [];
  renderDocumentSettings(preferences.document_types || []);
  const connection = drive.connected
    ? `Connected${drive.profile?.emailAddress ? ` as ${drive.profile.emailAddress}` : ""}.`
    : drive.configured
      ? "OAuth is configured but Drive is not connected. Connect to continue."
      : "Google OAuth is not configured. Set up credentials in DocVault first.";
  driveConnectionElement.textContent = connection;
  driveConnectionElement.dataset.connected = String(Boolean(drive.connected));
  renderSources(drive.sources || []);
  renderReview(review.items || []);
}

async function saveDocumentSettings() {
  const documentType = documentTypeSettingSelect.value;
  if (!documentType) throw new Error("Choose a document type.");
  const template = filenameTemplateInput.value.trim();
  const keywords = customKeywordsInput.value
    .split(/[\r\n,]+/)
    .map((term) => term.trim())
    .filter(Boolean);
  const result = await api(`/api/drive/document-settings/${encodeURIComponent(documentType)}`, {
    method: "PUT",
    body: JSON.stringify({
      filename_template: template || null,
      keywords,
    }),
  });
  documentSettingsByType[documentType] = result;
  showStatus("Drive naming template and vocabulary saved for future scans.", "success");
}

async function runAction(action) {
  try {
    await action();
  } catch (error) {
    showStatus(error.message || String(error), "error");
  }
}

async function registerDriveSource(writebackEnabled) {
  const folder = folderInput.value.trim();
  if (!folder) throw new Error("Open a Drive folder or paste its URL or ID.");
  if (writebackEnabled && !approvalCheckbox.checked) {
    throw new Error("Confirm that you approve DocVault renaming and moving files in Drive.");
  }
  await api("/api/drive/sources", {
    method: "POST",
    body: JSON.stringify({
      folder,
      recursive: document.querySelector("#recursive").checked,
      writeback_enabled: writebackEnabled,
    }),
  });
  showStatus(
    writebackEnabled
      ? "Folder approved. Starting the first Drive sync…"
      : "Folder added as read-only. Starting the first Drive sync…",
    "success",
  );
  await api("/api/drive/sync", { method: "POST" });
  await refreshDriveData();
}

async function connectDrive() {
  showStatus("Starting Google OAuth in your browser…");
  await api("/api/drive/connect", { method: "POST" });
  showStatus("Google Drive connected.", "success");
  await refreshDriveData();
}

async function syncDrive() {
  const result = await api("/api/drive/sync", { method: "POST" });
  showStatus(
    result.status === "already_running"
      ? "A Drive sync is already running."
      : result.status === "no_sources"
        ? "Add a Drive folder before syncing."
        : "Drive sync queued. Refresh to see progress and results.",
    "success",
  );
  await refreshDriveData();
}

async function loadCurrentPage() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id || !/^https?:/.test(tab.url || "")) {
    titleElement.textContent = "Open a regular web page to clip it.";
    clipButton.disabled = true;
    return;
  }
  try {
    const [page] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => ({ title: document.title || "", url: location.href }),
    });
    titleElement.textContent = page?.result?.title || page?.result?.url || "Untitled page";
    clipButton.disabled = false;
    const folderMatch = (tab.url || "").match(/\/folders\/([A-Za-z0-9_-]+)/);
    if (folderMatch && new URL(tab.url).hostname === "drive.google.com") {
      folderInput.value = tab.url;
    }
  } catch {
    titleElement.textContent = "This page does not allow content capture.";
    clipButton.disabled = true;
  }
}

async function saveCurrentPage() {
  clipButton.disabled = true;
  showStatus("Reading page…");
  try {
    const { backend, token } = await saveSettings();
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id || !/^https?:/.test(tab.url || "")) {
      throw new Error("Open a regular web page before saving.");
    }
    const [captured] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: (maximumLength) => {
        const title = document.title || "Web page";
        const url = location.href;
        const bodyText = document.body?.innerText || "";
        return { title, url, text: bodyText.slice(0, maximumLength), truncated: bodyText.length > maximumLength };
      },
      args: [MAX_PAGE_TEXT_LENGTH],
    });
    const page = captured?.result;
    if (!page?.text?.trim()) throw new Error("No readable text was found on this page.");

    const content = [
      page.title,
      `Source URL: ${page.url}`,
      "",
      page.text,
      ...(page.truncated ? ["", "[Page text truncated by DocVault Web Clipper.]"] : []),
      "",
    ].join("\n");
    const filename = `${(page.title || "web-page")
      .replace(/[<>:"/\\|?*\x00-\x1f]/g, "_")
      .replace(/[. ]+$/g, "")
      .trim()
      .slice(0, 100) || "web-page"}.txt`;
    const form = new FormData();
    form.append("file", new Blob([content], { type: "text/plain;charset=utf-8" }), filename);
    const response = await fetch(`${backend}/api/documents/upload`, {
      method: "POST",
      headers: { "X-API-Token": token },
      body: form,
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.detail || `DocVault returned HTTP ${response.status}.`);
    showStatus(`Saved as document ${result.document_id}.`, "success");
  } catch (error) {
    showStatus(error.message || String(error), "error");
  } finally {
    clipButton.disabled = false;
  }
}

approvalCheckbox.addEventListener("change", () => {
  addOrganizeButton.disabled = !approvalCheckbox.checked;
});
saveSettingsButton.addEventListener("click", () => runAction(async () => {
  await saveSettings();
  showStatus("Local DocVault connection saved.", "success");
  await refreshDriveData();
}));
document.querySelector("#connect-drive").addEventListener("click", () => runAction(connectDrive));
document.querySelector("#refresh-drive").addEventListener("click", () => runAction(refreshDriveData));
document.querySelector("#sync-drive").addEventListener("click", () => runAction(syncDrive));
documentTypeSettingSelect.addEventListener("change", loadSelectedDocumentSettings);
saveDocumentSettingsButton.addEventListener("click", () => runAction(saveDocumentSettings));
addReadOnlyButton.addEventListener("click", () => runAction(() => registerDriveSource(false)));
addOrganizeButton.addEventListener("click", () => runAction(() => registerDriveSource(true)));
clipButton.addEventListener("click", saveCurrentPage);

async function loadSettings() {
  const settings = await chrome.storage.local.get(["backend", "token"]);
  backendInput.value = settings.backend || "http://127.0.0.1:8000";
  tokenInput.value = settings.token || "";
  await loadCurrentPage();
  if (settings.token) {
    await runAction(refreshDriveData);
  } else {
    driveConnectionElement.textContent = "Save your local API token to connect to Drive.";
  }
}

loadSettings().catch((error) => showStatus(error.message || String(error), "error"));
