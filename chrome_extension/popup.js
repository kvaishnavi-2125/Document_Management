// DocVault Chrome Extension - Phase 2 UX
// Handles 3 states: Not Connected -> Connected -> Syncing/Done
// Folder picker, plain-language errors, retry per failed file, and recent documents list.

const backendInput = document.querySelector("#backend-input");
const tokenInput = document.querySelector("#token-input");
const connectionBadge = document.querySelector("#connection-badge");
const statusToast = document.querySelector("#status-toast");
const settingsDrawer = document.querySelector("#settings-drawer");

// State views
const stateNotConnected = document.querySelector("#state-not-connected");
const backendOfflineCard = document.querySelector("#backend-offline-card");
const driveNotConnectedCard = document.querySelector("#drive-not-connected-card");

const stateConnected = document.querySelector("#state-connected");
const folderDropdown = document.querySelector("#folder-dropdown");
const activeTabFolderBox = document.querySelector("#active-tab-folder-box");
const activeTabFolderName = document.querySelector("#active-tab-folder-name");
const btnUseActiveTab = document.querySelector("#btn-use-active-tab");
const manualFolderInput = document.querySelector("#manual-folder-input");
const btnApplyManualFolder = document.querySelector("#btn-apply-manual-folder");
const chkRecursive = document.querySelector("#chk-recursive");
const chkWriteback = document.querySelector("#chk-writeback");
const writebackWarning = document.querySelector("#writeback-warning");

const stateSyncingDone = document.querySelector("#state-syncing-done");
const syncInProgressCard = document.querySelector("#sync-in-progress-card");
const syncDoneCard = document.querySelector("#sync-done-card");
const syncFileProgress = document.querySelector("#sync-file-progress");

// Metrics
const lastSyncTimeElement = document.querySelector("#last-sync-time");
const metricFiled = document.querySelector("#metric-filed-count");
const metricReview = document.querySelector("#metric-review-count");
const metricFailed = document.querySelector("#metric-failed-count");

const doneFiled = document.querySelector("#done-filed-count");
const doneReview = document.querySelector("#done-review-count");
const doneFailed = document.querySelector("#done-failed-count");

// Recent Documents
const recentFilesList = document.querySelector("#recent-files-list");
const recentCountElement = document.querySelector("#recent-count");

// Primary Action Buttons
const btnCheckBackend = document.querySelector("#btn-check-backend");
const btnConnectDrive = document.querySelector("#btn-connect-drive");
const btnSyncNow = document.querySelector("#btn-sync-now");
const btnRefreshProgress = document.querySelector("#btn-refresh-progress");
const btnSyncAgain = document.querySelector("#btn-sync-again");

let activeDetectedFolder = null;
let currentDriveStatus = null;
let syncPoller = null;

// Helpers
function showToast(message, kind = "") {
  statusToast.textContent = message;
  statusToast.className = `status-toast ${kind}`;
}

async function getStoredSettings() {
  const data = await chrome.storage.local.get(["backend", "token"]);
  return {
    backend: data.backend || "http://127.0.0.1:8000",
    token: data.token || "dev-local-token",
  };
}

async function api(path, options = {}) {
  const { backend, token } = await getStoredSettings();
  try {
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
      const err = result.detail || `Server error (HTTP ${response.status})`;
      throw new Error(err);
    }
    return result;
  } catch (error) {
    if (error.name === "TypeError" && error.message.includes("fetch")) {
      throw new Error("DocVault app is not reachable on this computer. Please make sure python run.py is active.");
    }
    throw error;
  }
}

function setBadge(text, stateClass) {
  connectionBadge.textContent = text;
  connectionBadge.className = `badge-${stateClass}`;
}

function hideAllStates() {
  stateNotConnected.hidden = true;
  stateConnected.hidden = true;
  stateSyncingDone.hidden = true;
  backendOfflineCard.hidden = true;
  driveNotConnectedCard.hidden = true;
  syncInProgressCard.hidden = true;
  syncDoneCard.hidden = true;
}

// 1. Detect active Google Drive Tab
async function detectActiveDriveTab() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !tab.url || !tab.url.includes("drive.google.com/drive/folders/")) {
      activeTabFolderBox.hidden = true;
      activeDetectedFolder = null;
      return;
    }
    const match = tab.url.match(/folders\/([a-zA-Z0-9_-]+)/);
    if (match && match[1]) {
      const folderId = match[1];
      const title = (tab.title || "Google Drive Folder").replace(" - Google Drive", "").trim();
      activeDetectedFolder = { id: folderId, name: title };
      activeTabFolderName.textContent = title;
      activeTabFolderBox.hidden = false;
    }
  } catch (_) {
    activeTabFolderBox.hidden = true;
  }
}

// 2. Fetch Drive Folders for Picker
async function populateFolderPicker(sources) {
  folderDropdown.innerHTML = '<option value="">Choose a folder from Google Drive...</option>';
  try {
    const data = await api("/api/drive/folders");
    const folders = data.folders || [];
    const seen = new Set();
    
    // Add registered sources first
    for (const source of sources) {
      if (!source.folder_id || seen.has(source.folder_id)) continue;
      seen.add(source.folder_id);
      const opt = document.createElement("option");
      opt.value = source.folder_id;
      opt.textContent = `★ ${source.name || source.folder_id} (Currently Watched)`;
      opt.selected = true;
      folderDropdown.appendChild(opt);
    }

    // Add other folders
    for (const folder of folders) {
      if (seen.has(folder.id)) continue;
      seen.add(folder.id);
      const opt = document.createElement("option");
      opt.value = folder.id;
      opt.textContent = `📁 ${folder.name || folder.id}`;
      folderDropdown.appendChild(opt);
    }
  } catch (_) {
    // If folder list is not available, populate from registered sources
    for (const source of sources) {
      const opt = document.createElement("option");
      opt.value = source.folder_id;
      opt.textContent = `📁 ${source.name || source.folder_id}`;
      opt.selected = true;
      folderDropdown.appendChild(opt);
    }
  }
}

// 3. Render Recent Documents with Status and Open in DocVault
function renderRecentDocuments(sources) {
  recentFilesList.innerHTML = "";
  let allFiles = [];

  for (const source of sources) {
    for (const file of source.recent_files || []) {
      allFiles.push({
        ...file,
        sourceName: source.name,
      });
    }
  }

  if (allFiles.length === 0) {
    recentFilesList.innerHTML = '<p class="muted empty-placeholder">No documents synced yet. Connect and sync to see files here.</p>';
    recentCountElement.textContent = "";
    return;
  }

  recentCountElement.textContent = `(${allFiles.length})`;

  for (const file of allFiles.slice(0, 10)) {
    const item = document.createElement("div");
    item.className = "recent-file-item";

    const isFailed = file.status === "failed";
    const isNeedsReview = file.status === "needs_review" || file.status === "review_recommended";
    const statusText = isFailed
      ? "Failed"
      : isNeedsReview
        ? "Needs Review"
        : file.status === "duplicate"
          ? "Duplicate"
          : "Filed";

    const badgeClass = isFailed ? "badge-failed" : isNeedsReview ? "badge-review" : "badge-filed";
    const typeLabel = file.matched_document_type ? file.matched_document_type.replace(/_/g, " ").toUpperCase() : "Document";

    item.innerHTML = `
      <div class="recent-file-top">
        <span class="recent-file-name" title="${file.name || 'Unnamed'}">${file.name || "Document"}</span>
        <span class="badge ${badgeClass}">${statusText}</span>
      </div>
      <div class="recent-file-bottom">
        <span class="recent-file-type">${typeLabel}</span>
        <div class="recent-actions"></div>
      </div>
    `;

    const actionsDiv = item.querySelector(".recent-actions");

    if (isFailed && file.drive_file_id) {
      const retryBtn = document.createElement("button");
      retryBtn.className = "btn-file-action btn-retry";
      retryBtn.textContent = "Retry";
      retryBtn.title = file.last_error || "Retry processing this file";
      retryBtn.addEventListener("click", () => retryFile(file.drive_file_id, file.name));
      actionsDiv.appendChild(retryBtn);
    }

    if (file.document_id) {
      const openBtn = document.createElement("button");
      openBtn.className = "btn-file-action";
      openBtn.textContent = "Open in DocVault";
      openBtn.title = "Show file in Windows Explorer";
      openBtn.addEventListener("click", () => openDocument(file.document_id, file.name));
      actionsDiv.appendChild(openBtn);
    }

    recentFilesList.appendChild(item);
  }
}

// 4. Retry single failed file
async function retryFile(driveFileId, filename) {
  showToast(`Retrying ${filename || 'file'}...`);
  try {
    await api(`/api/drive/files/${encodeURIComponent(driveFileId)}/reprocess`, { method: "POST" });
    showToast(`Retrying ${filename}. Sync will re-evaluate contents.`, "success");
    await refreshState();
  } catch (err) {
    showToast(`Retry failed: ${err.message}`, "error");
  }
}

// 5. Open document in desktop app / Windows Explorer
async function openDocument(documentId, filename) {
  showToast(`Opening ${filename || 'document'}...`);
  const { backend, token } = await getStoredSettings();
  try {
    const res = await api(`/api/documents/${documentId}/open-folder`, { method: "POST" });
    if (res && res.status === "opened_drive") {
      showToast("Opened Drive folder in browser.", "success");
    } else {
      showToast(`Opened folder containing ${filename || 'document'}.`, "success");
    }
  } catch (_) {
    // If open-folder is not available, open preview in new tab
    const tokenParam = token ? `?token=${encodeURIComponent(token)}` : "";
    chrome.tabs.create({ url: `${backend}/api/documents/${documentId}/preview${tokenParam}` });
  }
}

// 6. Update counts and metrics
function updateMetrics(sources) {
  let filedCount = 0;
  let reviewCount = 0;
  let failedCount = 0;
  let lastSyncStr = "Never synced";

  for (const source of sources) {
    for (const file of source.recent_files || []) {
      if (file.status === "failed") {
        failedCount++;
      } else if (file.status === "needs_review" || file.status === "review_recommended") {
        reviewCount++;
      } else if (file.status === "processed" || file.status === "approved") {
        filedCount++;
      }
    }
    if (source.last_sync) {
      try {
        const d = new Date(source.last_sync);
        lastSyncStr = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      } catch (_) {
        lastSyncStr = source.last_sync;
      }
    }
  }

  metricFiled.textContent = filedCount;
  metricReview.textContent = reviewCount;
  metricFailed.textContent = failedCount;

  doneFiled.textContent = filedCount;
  doneReview.textContent = reviewCount;
  doneFailed.textContent = failedCount;

  lastSyncTimeElement.textContent = `Last synced: ${lastSyncStr}`;
}

// 7. Check if any source is actively syncing
function isSyncing(sources) {
  return sources.some(s => s.sync_status === "running" || s.sync_status === "in_progress");
}

// 8. Main State Controller
async function refreshState() {
  hideAllStates();

  // Test local backend connection
  let statusData;
  try {
    statusData = await api("/api/drive/status");
  } catch (err) {
    // STATE 1A: Backend Not Connected
    setBadge("Offline", "offline");
    stateNotConnected.hidden = false;
    backendOfflineCard.hidden = false;
    showToast("Local DocVault is offline.", "error");
    return;
  }

  currentDriveStatus = statusData;

  // Check Google Drive OAuth status
  if (!statusData.connected) {
    // STATE 1B: Drive Not Connected (Backend Online)
    setBadge("Ready", "online");
    stateNotConnected.hidden = false;
    driveNotConnectedCard.hidden = false;
    showToast("DocVault connected. Connect Google Drive to begin.", "success");
    return;
  }

  const sources = statusData.sources || [];
  updateMetrics(sources);
  renderRecentDocuments(sources);

  // Check if currently syncing
  if (isSyncing(sources)) {
    // STATE 3A: SYNCING IN PROGRESS
    setBadge("Syncing...", "syncing");
    stateSyncingDone.hidden = false;
    syncInProgressCard.hidden = false;

    const activeSource = sources.find(s => s.sync_current_file);
    if (activeSource && activeSource.sync_current_file) {
      syncFileProgress.textContent = `Processing: ${activeSource.sync_current_file}`;
    } else {
      syncFileProgress.textContent = "Organizing documents from your Google Drive...";
    }

    if (!syncPoller) {
      syncPoller = setInterval(refreshState, 2500);
    }
    return;
  } else {
    if (syncPoller) {
      clearInterval(syncPoller);
      syncPoller = null;
    }
  }

  // STATE 2: CONNECTED & IDLE
  setBadge("Connected", "online");
  stateConnected.hidden = false;
  await detectActiveDriveTab();
  await populateFolderPicker(sources);

  // Check writeback status of primary source
  if (sources.length > 0) {
    chkWriteback.checked = Boolean(sources[0].writeback_enabled);
    writebackWarning.hidden = !chkWriteback.checked;
  }
}

// Event Listeners

// 1. Settings Drawer Toggle
document.querySelector("#toggle-settings-btn").addEventListener("click", () => {
  settingsDrawer.hidden = !settingsDrawer.hidden;
});

document.querySelector("#close-settings-btn").addEventListener("click", () => {
  settingsDrawer.hidden = true;
});

document.querySelector("#save-settings-btn").addEventListener("click", async () => {
  const backend = backendInput.value.trim().replace(/\/+$/, "");
  const token = tokenInput.value.trim();
  await chrome.storage.local.set({ backend, token });
  settingsDrawer.hidden = true;
  showToast("Connection settings saved.", "success");
  await refreshState();
});

document.querySelector("#reset-settings-btn").addEventListener("click", async () => {
  backendInput.value = "http://127.0.0.1:8000";
  tokenInput.value = "dev-local-token";
  await chrome.storage.local.set({ backend: "http://127.0.0.1:8000", token: "dev-local-token" });
  showToast("Reset to local defaults.", "success");
  await refreshState();
});

// Copy run command
document.querySelector("#copy-command-btn").addEventListener("click", () => {
  navigator.clipboard.writeText("python run.py");
  showToast("Command copied to clipboard!", "success");
});

// Primary Button 1A: Check Connection
btnCheckBackend.addEventListener("click", async () => {
  btnCheckBackend.disabled = true;
  btnCheckBackend.textContent = "Checking...";
  await refreshState();
  btnCheckBackend.disabled = false;
  btnCheckBackend.textContent = "Check Connection";
});

// Primary Button 1B: Connect Google Drive (OAuth)
btnConnectDrive.addEventListener("click", async () => {
  btnConnectDrive.disabled = true;
  btnConnectDrive.textContent = "Opening Google Sign-In...";
  showToast("Starting Google authentication in your browser...");
  try {
    await api("/api/drive/connect", { method: "POST" });
    showToast("Google Drive connected successfully!", "success");
    await refreshState();
  } catch (err) {
    showToast(err.message, "error");
    btnConnectDrive.disabled = false;
    btnConnectDrive.textContent = "Connect Google Drive";
  }
});

// Writeback warning toggle
chkWriteback.addEventListener("change", () => {
  writebackWarning.hidden = !chkWriteback.checked;
});

// Folder Selection: Active Tab Shortcut
btnUseActiveTab.addEventListener("click", async () => {
  if (!activeDetectedFolder) return;
  btnUseActiveTab.disabled = true;
  showToast(`Adding folder “${activeDetectedFolder.name}”...`);
  try {
    await api("/api/drive/sources", {
      method: "POST",
      body: JSON.stringify({
        folder: activeDetectedFolder.id,
        name: activeDetectedFolder.name,
        recursive: chkRecursive.checked,
        writeback_enabled: chkWriteback.checked,
      }),
    });
    showToast(`Folder “${activeDetectedFolder.name}” approved. Starting sync...`, "success");
    await api("/api/drive/sync", { method: "POST" });
    await refreshState();
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btnUseActiveTab.disabled = false;
  }
});

// Folder Selection: Dropdown Changed
folderDropdown.addEventListener("change", async () => {
  const folderId = folderDropdown.value;
  if (!folderId) return;
  const folderText = folderDropdown.options[folderDropdown.selectedIndex]?.textContent || folderId;
  showToast(`Setting folder ${folderText}...`);
  try {
    await api("/api/drive/sources", {
      method: "POST",
      body: JSON.stringify({
        folder: folderId,
        recursive: chkRecursive.checked,
        writeback_enabled: chkWriteback.checked,
      }),
    });
    showToast("Folder selected.", "success");
    await refreshState();
  } catch (err) {
    showToast(err.message, "error");
  }
});

// Manual Folder Apply
btnApplyManualFolder.addEventListener("click", async () => {
  const input = manualFolderInput.value.trim();
  if (!input) return;
  showToast("Registering Drive folder...");
  try {
    await api("/api/drive/sources", {
      method: "POST",
      body: JSON.stringify({
        folder: input,
        recursive: chkRecursive.checked,
        writeback_enabled: chkWriteback.checked,
      }),
    });
    showToast("Folder added successfully.", "success");
    manualFolderInput.value = "";
    await refreshState();
  } catch (err) {
    showToast(err.message, "error");
  }
});

// Primary Button 2: Sync Documents Now
btnSyncNow.addEventListener("click", async () => {
  btnSyncNow.disabled = true;
  btnSyncNow.textContent = "Starting Sync...";
  showToast("Queueing Google Drive sync...");
  try {
    const res = await api("/api/drive/sync", { method: "POST" });
    if (res.status === "no_sources") {
      showToast("Please choose a folder to sync first.", "error");
    } else {
      showToast("Sync started.", "success");
    }
    await refreshState();
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btnSyncNow.disabled = false;
    btnSyncNow.textContent = "Sync Documents Now";
  }
});

// Primary Button 3A: Refresh Progress
btnRefreshProgress.addEventListener("click", async () => {
  await refreshState();
});

// Primary Button 3B: Sync Again
btnSyncAgain.addEventListener("click", async () => {
  btnSyncAgain.disabled = true;
  showToast("Starting new sync...");
  try {
    await api("/api/drive/sync", { method: "POST" });
    await refreshState();
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btnSyncAgain.disabled = false;
  }
});

// Initial boot
(async () => {
  const { backend, token } = await getStoredSettings();
  backendInput.value = backend;
  tokenInput.value = token;
  await refreshState();
})();
