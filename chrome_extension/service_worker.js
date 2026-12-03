function normalizeBackend(value) {
  const url = new URL(value || "http://127.0.0.1:8000");
  if (
    url.protocol !== "http:" ||
    !["127.0.0.1", "localhost"].includes(url.hostname)
  ) {
    throw new Error("DocVault must use a loopback API address.");
  }
  return url.origin;
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  const supportedMessages = [
    "DRIVE_PROGRESS",
    "DRIVE_DOCUMENT_INFO",
    "DRIVE_FILE_INFO",
    "DRIVE_RETRY_FILE",
    "DRIVE_SYNC",
    "DRIVE_REVIEW",
    "DRIVE_CATEGORIES",
    "DRIVE_ADD_CATEGORY",
    "DRIVE_PREVIEW",
    "DRIVE_CORRECT",
    "DRIVE_REPROCESS",
    "ASSISTANT_CHAT",
    "DRIVE_SEARCH",
    "DRIVE_TAGS",
    "DRIVE_EMAIL",
    "DRIVE_PRINT",
    "DRIVE_DOWNLOAD",
    "DRIVE_STATUS",
    "DRIVE_FOLDERS",
  ];
  if (!supportedMessages.includes(message?.type)) return false;

  (async () => {
    const settings = await chrome.storage.local.get(["backend", "token"]);
    const token = settings.token || "dev-local-token";
    const backend = normalizeBackend(settings.backend);
    const headers = { "X-API-Token": token };
    if (message.type === "DRIVE_DOWNLOAD") {
      const url = new URL(`${backend}${message.path}`);
      const downloadId = await chrome.downloads.download({
        url: url.href,
        headers: [{ name: "X-API-Token", value: token }],
        saveAs: true,
      });
      sendResponse({ ok: true, result: { download_id: downloadId } });
      return;
    }
    if (message.type === "DRIVE_PREVIEW") {
      const query = message.reveal ? "?reveal=true" : "";
      const response = await fetch(`${backend}/api/documents/${message.documentId}/preview${query}`, { headers });
      if (!response.ok) throw new Error(`Document preview returned HTTP ${response.status}.`);
      const bytes = new Uint8Array(await response.arrayBuffer());
      let binary = "";
      for (let offset = 0; offset < bytes.length; offset += 0x8000) {
        binary += String.fromCharCode(...bytes.subarray(offset, offset + 0x8000));
      }
      const dataUrl = `data:${response.headers.get("content-type") || "image/png"};base64,${btoa(binary)}`;
      sendResponse({
        ok: true,
        result: {
          url: dataUrl,
          hasAadhaar: response.headers.get("X-DocVault-Has-Aadhaar") === "1",
          masked: response.headers.get("X-DocVault-Masked") === "1",
        },
      });
      return;
    }
    const routes = {
      DRIVE_PROGRESS: ["/api/drive/progress", "GET"],
      DRIVE_STATUS: ["/api/drive/status", "GET"],
      DRIVE_FOLDERS: ["/api/drive/folders", "GET"],
      DRIVE_DOCUMENT_INFO: [`/api/drive/documents/${message.documentId}`, "GET"],
      DRIVE_FILE_INFO: [`/api/drive/files/${encodeURIComponent(message.driveFileId)}`, "GET"],
      DRIVE_RETRY_FILE: [`/api/drive/files/${encodeURIComponent(message.driveFileId)}/reprocess`, "POST"],
      DRIVE_SYNC: ["/api/drive/sync", "POST"],
      DRIVE_REVIEW: ["/api/review", "GET"],
      DRIVE_CATEGORIES: ["/api/drive/categories", "GET"],
      DRIVE_ADD_CATEGORY: ["/api/drive/categories", "POST"],
      DRIVE_CORRECT: [`/api/review/${message.documentId}/correct`, "POST"],
      DRIVE_REPROCESS: [`/api/documents/reprocess/${message.documentId}`, "POST"],
      ASSISTANT_CHAT: ["/api/assistant/chat", "POST"],
      DRIVE_SEARCH: ["/api/search", "GET"],
      DRIVE_TAGS: [`/api/documents/${message.documentId}/tags`, "PUT"],
      DRIVE_EMAIL: [`/api/email/send/${message.documentId}`, "POST"],
      DRIVE_PRINT: [`/api/documents/${message.documentId}/print`, "POST"],
    };
    let [route, method] = routes[message.type];
    if (message.type === "DRIVE_SEARCH") {
      const query = new URLSearchParams({ drive_only: "true" });
      for (const [key, value] of Object.entries(message.filters || {})) {
        if (value) query.set(key, value);
      }
      route = `${route}?${query}`;
    }
    const response = await fetch(`${backend}${route}`, {
      method,
      ...(message.type === "DRIVE_DOCUMENT_INFO" ? { cache: "no-store" } : {}),
      headers: {
        ...headers,
        ...([
          "DRIVE_CORRECT", "DRIVE_ADD_CATEGORY", "ASSISTANT_CHAT",
          "DRIVE_TAGS", "DRIVE_EMAIL",
        ].includes(message.type)
          ? { "Content-Type": "application/json" }
          : {}),
      },
      ...(message.type === "DRIVE_CORRECT"
        ? { body: JSON.stringify(message.correction) }
        : message.type === "DRIVE_ADD_CATEGORY"
          ? { body: JSON.stringify({ name: message.name }) }
          : message.type === "ASSISTANT_CHAT"
            ? { body: JSON.stringify({ question: message.question, history: message.history || [] }) }
            : message.type === "DRIVE_TAGS"
              ? { body: JSON.stringify({ tags: message.tags }) }
              : message.type === "DRIVE_EMAIL"
                ? { body: JSON.stringify(message.email) }
          : {}),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(result.detail || `DocVault returned HTTP ${response.status}.`);
    }
    sendResponse({ ok: true, result });
  })().catch((error) => sendResponse({ ok: false, error: error.message || String(error) }));

  return true;
});
