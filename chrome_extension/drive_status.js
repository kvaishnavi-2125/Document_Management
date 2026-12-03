(() => {
  if (window.__docVaultDriveStatusLoaded) return;
  window.__docVaultDriveStatusLoaded = true;

  const host = document.createElement("div");
  host.id = "docvault-drive-status";
  const shadow = host.attachShadow({ mode: "closed" });
  const style = document.createElement("style");
  style.textContent = `
    :host { all: initial; }
    .dashboard-overlay { position: fixed; inset: 0; z-index: 2147483646;
      display: grid; place-items: center; padding: 16px; background: #0f172a66; }
    .dashboard-overlay[hidden] { display: none; }
    .panel {
      display: flex; flex-direction: column; width: min(620px, calc(100vw - 32px));
      max-height: min(84vh, 760px); overflow: hidden;
      color: #172033; background: #fff; border: 1px solid #cbd5e1;
      border-radius: 14px; box-shadow: 0 18px 55px #0f172a44;
      font: 13px/1.45 "Segoe UI", Arial, sans-serif;
    }
    .head { display: grid; grid-template-columns: minmax(0, 1fr) 30px; gap: 11px;
      padding: 14px; color: #fff; background: linear-gradient(120deg, #367f77, #2c8178);
      border-radius: 11px 11px 0 0; }
    .head-title { display: flex; align-items: center; min-height: 30px; font-size: 15px; font-weight: 750; }
    .head-actions { display: grid; grid-column: 1 / -1; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 9px; }
    .head button { min-height: 39px; border: 1px solid #ffffff66; border-radius: 9px;
      color: white; background: #ffffff18; font: inherit; font-size: 12px; font-weight: 700;
      cursor: pointer; transition: background .15s ease, transform .15s ease; }
    .head button:hover { background: #ffffff30; transform: translateY(-1px); }
    .head button:focus-visible, .actions button:focus-visible { outline: 2px solid white; outline-offset: 2px; }
    .head .search-button, .head .ask-button, .head .review-button {
      color: #2c8178; background: white; border-color: white; }
    .head .search-button:hover, .head .ask-button:hover, .head .review-button:hover { background: #e5f3f0; }
    .head .minimize-button { grid-column: 2; grid-row: 1; width: 30px; min-height: 30px;
      border-color: #ffffff44; font-size: 18px; }
    .body { flex: 1; min-height: 0; padding: 12px 14px; overflow: auto; }
    .status { margin: 0 0 10px; }
    .source { margin-top: 9px; padding: 10px; border: 1px solid #e2e8f0;
      border-radius: 9px; background: #fff; }
    .source strong { display: block; overflow-wrap: anywhere; }
    .muted { margin: 4px 0; color: #64748b; font-size: 12px; overflow-wrap: anywhere; }
    .error { color: #b42318; }
    .progress { height: 7px; margin: 7px 0; overflow: hidden; background: #e2e8f0; border-radius: 5px; }
    .progress > div { height: 100%; background: #2c8178; transition: width .2s ease; }
    .progress.indeterminate > div { width: 35%; animation: progress-slide 1.1s ease-in-out infinite alternate; }
    @keyframes progress-slide { from { transform: translateX(-10%); } to { transform: translateX(190%); } }
    .files { max-height: 230px; margin: 6px 0 0; padding: 0 4px 0 17px;
      overflow-y: auto; font-size: 11px; }
    .files li { margin: 3px 0; overflow-wrap: anywhere; }
    .file-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 7px; }
    .file-row span { overflow-wrap: anywhere; }
    .file-row button { flex: 0 0 auto; padding: 3px 7px; border: 0; border-radius: 5px;
      color: #2c8178; background: #e5f3f0; font-size: 10px; font-weight: 700; cursor: pointer; }
    .review { padding: 8px; border: 1px solid #f59e0b; border-radius: 8px; background: #fffbeb; }
    .review button { width: 100%; padding: 8px; border: 0; border-radius: 7px;
      color: white; background: #2c8178; font-weight: 700; cursor: pointer; }
    .actions { display: flex; gap: 8px; margin-top: 13px; }
    .actions button { flex: 1; min-height: 39px; padding: 8px 10px; border: 0; border-radius: 9px;
      color: white; background: #2c8178; font-weight: 700; cursor: pointer; }
    .actions button.secondary { color: #2c8178; background: #e5f3f0; }
    .actions button:disabled { opacity: .55; cursor: wait; }
    .modal-overlay { position: fixed; inset: 0; z-index: 2147483647; display: grid;
      place-items: center; padding: 16px; background: #0f172a88; }
    .modal-overlay[hidden] { display: none; }
    .modal { width: min(560px, 94vw); max-height: 92vh; overflow: auto; background: white;
      border-radius: 12px; box-shadow: 0 16px 48px #0f172a55; color: #172033; }
    .modal-head { display: flex; justify-content: space-between; padding: 16px 20px;
      border-bottom: 1px solid #e2e8f0; font-size: 20px; font-weight: 600; }
    .modal-head button { border: 0; background: transparent; color: #64748b; font-size: 24px; cursor: pointer; }
    .modal-body { padding: 16px 20px; }
    .modal label { display: block; margin: 12px 0 6px; font-weight: 600; }
    .modal input, .modal select { box-sizing: border-box; width: 100%; padding: 10px;
      border: 1px solid #cbd5e1; border-radius: 7px; color: #172033; background: white; font: inherit; }
    .modal input[hidden] { display: none; }
    .preview-frame { height: min(65vh, 700px); display: flex; align-items: center; justify-content: center;
      overflow: hidden; border: 1px solid #e2e8f0; border-radius: 8px; background: #f8fafc; }
    .preview-frame img { display: block; width: 100%; height: 100%; min-width: 0; min-height: 0;
      object-fit: contain; }
    .chat-overlay { position: fixed; inset: 0; z-index: 2147483647; display: grid;
      align-items: end; justify-items: end; padding: 20px; pointer-events: none; }
    .chat-overlay[hidden] { display: none; }
    .chat { display: flex; flex-direction: column; width: min(360px, 90vw); height: min(480px, 75vh);
      pointer-events: auto; overflow: hidden; color: #172033; background: white; border: 1px solid #cbd5e1;
      border-radius: 12px; box-shadow: 0 12px 36px #0f172a55; font: 13px/1.45 "Segoe UI", Arial, sans-serif; }
    .chat-head { display: flex; justify-content: space-between; padding: 12px 14px;
      color: white; background: linear-gradient(120deg, #367f77, #2c8178); font-weight: 700; }
    .chat-head button { border: 0; color: white; background: transparent; font-size: 18px; cursor: pointer; }
    .chat-messages { flex: 1; overflow: auto; padding: 12px; }
    .chat-message { max-width: 90%; margin: 7px 0; padding: 8px 10px; border-radius: 9px;
      white-space: pre-wrap; overflow-wrap: anywhere; }
    .chat-message.assistant { background: #f1f5f9; }
    .chat-message.user { margin-left: auto; color: white; background: #2c8178; }
    .chat-form { display: flex; gap: 6px; padding: 10px; border-top: 1px solid #e2e8f0; }
    .chat-form input { min-width: 0; flex: 1; padding: 9px; border: 1px solid #cbd5e1; border-radius: 7px; font: inherit; }
    .chat-form button { padding: 8px 11px; border: 0; border-radius: 7px; color: white; background: #2c8178; font-weight: 700; cursor: pointer; }
    .chat-form button:disabled { opacity: .6; cursor: wait; }
    .search-overlay { position: fixed; inset: 0; z-index: 2147483647; display: grid;
      place-items: center; padding: 16px; background: #0f172a88; }
    .search-overlay[hidden] { display: none; }
    .search-modal { display: flex; flex-direction: column; width: min(860px, 96vw); max-height: 92vh;
      overflow: hidden; color: #172033; background: #f7faf9; border: 1px solid #c8e3de;
      border-radius: 18px; box-shadow: 0 24px 70px #10143b44; font: 13px/1.45 "Segoe UI", Arial, sans-serif; }
    .search-head { display: flex; align-items: center; justify-content: space-between; padding: 18px 22px;
      color: white; background: linear-gradient(115deg, #367f77, #2c8178 65%, #58a89e);
      font-size: 18px; font-weight: 700; }
    .search-head div { display: grid; gap: 3px; }
    .search-head small { color: #e5f3f0; font-size: 12px; font-weight: 400; }
    .search-head button { width: 34px; height: 34px; border: 1px solid #ffffff55; border-radius: 10px;
      color: white; background: #ffffff18; font-size: 20px; cursor: pointer; }
    .search-filters { display: grid; gap: 12px; padding: 18px 22px 12px; }
    .search-primary { display: flex; align-items: end; gap: 9px; }
    .search-primary label { flex: 1; }
    .search-primary > button { min-height: 40px; padding: 0 18px; border: 0; border-radius: 10px;
      color: white; background: #2c8178; font-weight: 700; cursor: pointer; }
    .search-filters label { display: block; min-width: 0; color: #475569; font-size: 12px; font-weight: 700; }
    .search-filters input, .search-filters select, .email-controls input, .email-controls textarea {
      box-sizing: border-box; width: 100%; min-height: 39px; margin-top: 5px; padding: 9px 11px;
      border: 1px solid #d7deeb; border-radius: 9px; background: white; color: #172033; font: inherit; }
    .search-filters input:focus, .search-filters select:focus, .email-controls input:focus,
    .email-controls textarea:focus, .search-result-tags input:focus { outline: 2px solid #58a89e; border-color: transparent; }
    .advanced-filters { border: 1px solid #e2e8f0; border-radius: 11px; background: white; }
    .advanced-filters summary { padding: 10px 12px; color: #2c8178; font-weight: 700; cursor: pointer; }
    .bulk-actions { margin: 0 22px 12px; border: 1px solid #e2e8f0; border-radius: 11px; background: white; }
    .bulk-actions summary { padding: 10px 12px; color: #475569; font-weight: 700; cursor: pointer; }
    .bulk-actions .search-actions { padding: 0 12px 12px; }
    .advanced-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px;
      padding: 0 12px 12px; }
    .search-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
      padding: 0 22px 14px; }
    .search-actions button, .search-results button, .email-controls button { padding: 8px 12px; border: 0;
      border-radius: 9px; color: #2c8178; background: #e5f3f0; font-weight: 700; cursor: pointer; }
    .search-actions button.primary, .email-controls button.primary { color: white; background: #2c8178; }
    .search-actions button.secondary, .search-results button.secondary { color: #475569; background: #e9eef6; }
    .search-actions button:disabled, .search-results button:disabled { opacity: .55; cursor: wait; }
    .email-controls { display: grid; grid-template-columns: 1fr 1fr; gap: 10px;
      margin: 0 22px 12px; padding: 14px; border: 1px solid #c8e3de; border-radius: 14px;
      background: linear-gradient(145deg, #e5f3f0, #f7faf9); }
    .email-controls[hidden] { display: none; }
    .email-heading { grid-column: 1 / -1; display: grid; gap: 2px; }
    .email-heading strong { color: #245a54; font-size: 14px; }
    .email-heading span { color: #64748b; font-size: 12px; }
    .email-field { display: block; min-width: 0; color: #475569; font-size: 12px; font-weight: 700; }
    .email-controls textarea { min-height: 60px; resize: vertical; }
    .email-submit-row { grid-column: 1 / -1; display: flex; justify-content: flex-end; }
    .email-controls .email-submit-row button { min-width: 150px; min-height: 39px; }
    .search-results { min-height: 170px; max-height: 48vh; overflow: auto; padding: 0 22px 18px; }
    .search-summary { position: sticky; top: 0; z-index: 1; margin: 0; padding: 8px 0;
      color: #64748b; background: #f8faff; font-size: 12px; }
    .search-result { margin: 8px 0; padding: 12px; border: 1px solid #e2e8f0; border-radius: 12px;
      background: white; box-shadow: 0 2px 8px #0f172a08; }
    .search-result:hover { border-color: #c8e3de; box-shadow: 0 5px 14px #2c817818; }
    .search-result-head { display: flex; align-items: flex-start; gap: 8px; }
    .search-result-head input { width: 16px; height: 16px; margin: 2px 0 0; accent-color: #2c8178; }
    .search-result-head strong { color: #1e293b; overflow-wrap: anywhere; }
    .search-result small { display: block; margin: 5px 0 0 24px; color: #64748b; }
    .search-result-tags { display: flex; gap: 6px; margin-top: 6px; }
    .search-result-tags input { flex: 1; min-width: 0; padding: 6px; border: 1px solid #cbd5e1; border-radius: 5px; }
    .tag-editor { margin: 8px 0 0 24px; color: #2c8178; font-size: 12px; }
    .tag-editor summary { cursor: pointer; font-weight: 700; }
    .search-empty { display: grid; justify-items: center; gap: 6px; padding: 30px 12px; text-align: center;
      color: #64748b; border: 1px dashed #cbd5e1; border-radius: 14px; background: white; }
    .search-empty strong { color: #334155; font-size: 14px; }
    @media (max-width: 620px) {
      .search-modal { width: 96vw; max-height: 94vh; }
      .advanced-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .email-controls { grid-template-columns: 1fr; }
      .email-heading, .email-submit-row { grid-column: auto; }
      .search-results { max-height: 42vh; }
    }
    .modal-foot { display: flex; justify-content: flex-end; gap: 8px; padding: 12px 20px;
      border-top: 1px solid #e2e8f0; }
    .modal-foot button { min-width: 112px; padding: 10px 14px; border: 0; border-radius: 8px;
      color: #334155; background: #e2e8f0; font-weight: 700; cursor: pointer; }
    .modal-foot button.primary { color: white; background: #2c8178; }
    .modal-foot button:disabled { opacity: .6; cursor: wait; }
    .collapsed { position: fixed; right: 20px; bottom: 20px; z-index: 2147483647;
      padding: 11px 14px; border: 0; border-radius: 24px; color: white;
      background: #2c8178; box-shadow: 0 8px 24px #0f172a33; font-weight: 700; cursor: pointer; }
    @media (max-width: 480px) {
      .dashboard-overlay { padding: 8px; }
      .panel { width: calc(100vw - 16px); max-height: 90vh; }
      .head { padding: 11px; }
      .body { padding: 10px; }
      .files { max-height: 34vh; }
    }
    .success-toast { position: fixed; top: 24px; left: 50%; z-index: 2147483647;
      display: flex; align-items: center; gap: 12px; min-width: 280px; max-width: min(440px, 90vw);
      padding: 14px 18px; transform: translateX(-50%); color: #174f46;
      border: 1px solid #a7d8ca; border-radius: 14px; background: #f0fbf7;
      box-shadow: 0 12px 36px #0f172a33; font: 14px/1.4 "Segoe UI", Arial, sans-serif;
      animation: toast-in .2s ease-out; }
    .success-toast[hidden] { display: none; }
    .success-icon { display: grid; flex: 0 0 30px; width: 30px; height: 30px;
      place-items: center; color: white; border-radius: 50%; background: #2c8178;
      font-size: 18px; font-weight: 700; }
    .success-copy { display: grid; gap: 2px; }
    .success-copy strong { font-size: 14px; }
    .success-copy span { color: #52736d; font-size: 12px; }
    @keyframes toast-in { from { opacity: 0; translate: 0 -8px; } to { opacity: 1; translate: 0 0; } }
  `;
  shadow.append(style);

  const successToast = element("div", "success-toast");
  successToast.setAttribute("role", "status");
  successToast.setAttribute("aria-live", "polite");
  successToast.hidden = true;
  const successCopy = element("span", "success-copy");
  successCopy.append(
    element("strong", "", "Email sent successfully"),
    element("span", "success-detail", ""),
  );
  successToast.append(element("span", "success-icon", "✓"), successCopy);
  shadow.append(successToast);
  let successToastTimer;

  const dashboardOverlay = element("div", "dashboard-overlay");
  dashboardOverlay.hidden = true;
  const panel = document.createElement("section");
  panel.className = "panel";
  const header = document.createElement("div");
  header.className = "head";
  const heading = document.createElement("strong");
  heading.className = "head-title";
  heading.textContent = "DocVault Drive Organizer";
  const searchButton = element("button", "search-button", "Search files");
  searchButton.type = "button";
  searchButton.title = "Search documents in your connected Google Drive folder";
  const searchOverlay = element("div", "search-overlay");
  searchOverlay.hidden = true;
  const searchModal = element("section", "search-modal");
  const searchHeader = element("header", "search-head");
  const searchTitle = element("div", "");
  searchTitle.append(
    element("span", "", "Search Drive documents"),
    element("small", "", "Find, select, and manage files in your connected Drive library."),
  );
  searchHeader.append(searchTitle);
  const closeSearchButton = element("button", "", "×");
  closeSearchButton.type = "button";
  closeSearchButton.setAttribute("aria-label", "Close document search");
  searchHeader.append(closeSearchButton);
  const searchFilters = element("form", "search-filters");
  const searchPrimary = element("div", "search-primary");
  const queryInput = document.createElement("input");
  queryInput.type = "search";
  queryInput.placeholder = "Name, document type, or OCR content";
  queryInput.setAttribute("aria-label", "Search by name, document type, or OCR content");
  const typeSelect = document.createElement("select");
  const typeAny = element("option", "", "All document types");
  typeAny.value = "";
  typeSelect.append(typeAny);
  const tagInput = document.createElement("input");
  tagInput.placeholder = "Tag";
  const dateFromInput = document.createElement("input");
  dateFromInput.type = "date";
  const dateToInput = document.createElement("input");
  dateToInput.type = "date";
  const sizeSelect = document.createElement("select");
  for (const [value, label] of [["", "Any page size"], ["A4", "A4"], ["A5", "A5"], ["ID-1", "ID card"]]) {
    const option = element("option", "", label);
    option.value = value;
    sizeSelect.append(option);
  }
  const extensionSelect = document.createElement("select");
  for (const [value, label] of [
    ["", "Any file type"], ["pdf", "PDF"], ["jpg", "JPG"], ["jpeg", "JPEG"],
    ["png", "PNG"], ["tif", "TIF"], ["tiff", "TIFF"], ["docx", "DOCX"],
    ["html", "HTML"], ["txt", "TXT"],
  ]) {
    const option = element("option", "", label);
    option.value = value;
    extensionSelect.append(option);
  }
  const queryField = element("label", "", "Search your Drive library");
  queryField.append(queryInput);
  searchPrimary.append(queryField);
  const runSearchButton = element("button", "primary", "Search");
  runSearchButton.type = "submit";
  searchPrimary.append(runSearchButton);
  const advancedFilters = element("details", "advanced-filters");
  const advancedSummary = element("summary", "", "More filters");
  const advancedGrid = element("div", "advanced-grid");
  for (const [label, control] of [
    ["Document type", typeSelect], ["Tag", tagInput],
    ["From date", dateFromInput], ["To date", dateToInput],
    ["Measured size", sizeSelect], ["File type", extensionSelect],
  ]) {
    const field = element("label", "", label);
    field.append(control);
    advancedGrid.append(field);
  }
  advancedFilters.append(advancedSummary, advancedGrid);
  searchFilters.append(searchPrimary, advancedFilters);
  const searchActionRow = element("div", "search-actions");
  const selectAllButton = element("button", "secondary", "Select all");
  selectAllButton.type = "button";
  const mergeButton = element("button", "secondary", "Merge to PDF");
  mergeButton.type = "button";
  const printButton = element("button", "secondary", "Print with mark");
  printButton.type = "button";
  const emailButton = element("button", "secondary", "Email selected");
  emailButton.type = "button";
  const downloadButton = element("button", "secondary", "Download selected");
  downloadButton.type = "button";
  searchActionRow.append(selectAllButton, mergeButton, printButton, emailButton, downloadButton);
  const bulkActions = element("details", "bulk-actions");
  bulkActions.append(
    element("summary", "", "Actions for selected documents"),
    searchActionRow,
  );
  const emailControls = element("div", "email-controls");
  emailControls.hidden = true;
  const emailHeading = element("div", "email-heading");
  emailHeading.append(
    element("strong", "", "Email selected documents"),
    element("span", "", "The selected Drive files will be sent as attachments."),
  );
  const emailRecipient = document.createElement("input");
  emailRecipient.type = "email";
  emailRecipient.placeholder = "Recipient email";
  emailRecipient.setAttribute("aria-label", "Recipient email");
  const emailSubject = document.createElement("input");
  emailSubject.placeholder = "Email subject";
  emailSubject.setAttribute("aria-label", "Email subject");
  const emailBody = document.createElement("textarea");
  emailBody.placeholder = "Optional message";
  emailBody.setAttribute("aria-label", "Optional email message");
  const sendEmailButton = element("button", "primary", "Send email");
  sendEmailButton.type = "button";
  const recipientField = element("label", "email-field", "Recipient");
  recipientField.append(emailRecipient);
  const subjectField = element("label", "email-field", "Subject");
  subjectField.append(emailSubject);
  const messageField = element("label", "email-field", "Message (optional)");
  messageField.append(emailBody);
  const emailSubmitRow = element("div", "email-submit-row");
  emailSubmitRow.append(sendEmailButton);
  emailControls.append(emailHeading, recipientField, subjectField, messageField, emailSubmitRow);
  const searchResults = element("div", "search-results");
  const searchEmpty = element("div", "search-empty");
  searchEmpty.append(
    element("strong", "", "Your Drive library, all in one place"),
    element("span", "", "Search by document name or open More filters to narrow the results."),
  );
  searchResults.append(searchEmpty);
  searchModal.append(searchHeader, searchFilters, bulkActions, emailControls, searchResults);
  searchOverlay.append(searchModal);
  const closeButton = document.createElement("button");
  closeButton.className = "minimize-button";
  closeButton.type = "button";
  closeButton.setAttribute("aria-label", "Minimize DocVault status");
  closeButton.textContent = "−";
  const askButton = element("button", "ask-button", "Ask DocVault");
  askButton.type = "button";
  askButton.title = "Ask about documents in your Drive library or expiry dates";
  const reviewButton = element("button", "review-button", "Review");
  reviewButton.type = "button";
  reviewButton.title = "Jump to documents that need review";
  const chatOverlay = element("div", "chat-overlay");
  chatOverlay.hidden = true;
  const chat = element("section", "chat");
  const chatHeader = element("header", "chat-head");
  chatHeader.append(element("span", "", "DocVault assistant"));
  const closeChatButton = element("button", "", "×");
  closeChatButton.type = "button";
  closeChatButton.setAttribute("aria-label", "Close DocVault assistant");
  chatHeader.append(closeChatButton);
  const chatMessages = element("div", "chat-messages");
  const chatForm = element("form", "chat-form");
  const chatInput = document.createElement("input");
  chatInput.type = "text";
  chatInput.maxLength = 500;
  chatInput.placeholder = "Ask about your documents…";
  chatInput.setAttribute("aria-label", "Ask DocVault a question");
  const chatSubmit = element("button", "", "Send");
  chatSubmit.type = "submit";
  chatForm.append(chatInput, chatSubmit);
  chat.append(chatHeader, chatMessages, chatForm);
  chatOverlay.append(chat);
  const chatHistory = [];
  const headerActions = element("div", "head-actions");
  headerActions.append(searchButton, askButton, reviewButton);
  header.append(heading, closeButton, headerActions);
  const body = document.createElement("div");
  body.className = "body";
  panel.append(header, body);
  dashboardOverlay.append(panel);

  const collapsedButton = document.createElement("button");
  collapsedButton.className = "collapsed";
  collapsedButton.type = "button";
  collapsedButton.textContent = "DocVault";
  collapsedButton.hidden = false;
  const modalOverlay = element("div", "modal-overlay");
  modalOverlay.hidden = true;
  shadow.append(dashboardOverlay, collapsedButton, modalOverlay, chatOverlay, searchOverlay);
  document.documentElement.append(host);

  let reviewItems = [];
  let categories = [];
  let activeReviewId = null;
  let activeProcessDialog = false;
  const dismissedReviewIds = new Set();
  const selectedSearchIds = () => Array.from(
    searchResults.querySelectorAll(".search-result input[type=checkbox]:checked"),
    (checkbox) => Number(checkbox.value),
  );
  function currentSearchFilters() {
    return {
      q: queryInput.value.trim(),
      type: typeSelect.value,
      tag: tagInput.value.trim(),
      date_from: dateFromInput.value,
      date_to: dateToInput.value,
      size: sizeSelect.value,
      file_type: extensionSelect.value,
    };
  }
  function updateSearchTypes() {
    const selected = typeSelect.value;
    typeSelect.replaceChildren(typeAny);
    const types = [...new Set(categories.flatMap((category) => category.document_types || []))].sort();
    for (const type of types) {
      const option = element("option", "", type.replaceAll("_", " "));
      option.value = type;
      typeSelect.append(option);
    }
    typeSelect.value = selected;
  }
  async function runSearch() {
    searchResults.replaceChildren(element("p", "muted", "Searching indexed Drive documents…"));
    try {
      const result = await send("DRIVE_SEARCH", { filters: currentSearchFilters() });
      searchResults.replaceChildren();
      if (!result.results.length) {
        const empty = element("div", "search-empty");
        empty.append(
          element("strong", "", "No matching documents"),
          element("span", "", "Try another name or adjust More filters."),
        );
        searchResults.append(empty);
        return;
      }
      searchResults.append(element("p", "search-summary", `${result.total} document(s) · showing up to 100`));
      for (const documentRecord of result.results) {
        const card = element("article", "search-result");
        const resultHead = element("label", "search-result-head");
        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.value = String(documentRecord.id);
        const title = element("strong", "", documentRecord.current_filename);
        resultHead.append(checkbox, title);
        card.append(resultHead);
        const tagsRow = element("div", "search-result-tags");
        const tags = document.createElement("input");
        tags.value = (documentRecord.tags || []).join(", ");
        tags.setAttribute("aria-label", `Tags for ${documentRecord.current_filename}`);
        const saveTags = element("button", "secondary", "Save tags");
        saveTags.type = "button";
        saveTags.addEventListener("click", async () => {
          saveTags.disabled = true;
          try {
            await send("DRIVE_TAGS", {
              documentId: documentRecord.id,
              tags: tags.value.split(",").map((tag) => tag.trim()).filter(Boolean),
            });
            await runSearch();
          } catch (error) {
            showSearchNotice(`Could not update tags: ${error.message}`);
          } finally {
            saveTags.disabled = false;
          }
        });
        tagsRow.append(tags, saveTags);
        const tagEditor = element("details", "tag-editor");
        tagEditor.append(element("summary", "", "Edit tags"), tagsRow);
        card.append(tagEditor);
        searchResults.append(card);
      }
    } catch (error) {
      searchResults.replaceChildren(element("p", "error", `Search failed: ${error.message}`));
    }
  }
  searchButton.addEventListener("click", () => {
    searchOverlay.hidden = false;
    updateSearchTypes();
    queryInput.focus();
  });
  closeSearchButton.addEventListener("click", () => { searchOverlay.hidden = true; });
  searchFilters.addEventListener("submit", (event) => {
    event.preventDefault();
    runSearch();
  });
  selectAllButton.addEventListener("click", () => {
    const boxes = searchResults.querySelectorAll(".search-result input[type=checkbox]");
    const shouldSelect = Array.from(boxes).some((checkbox) => !checkbox.checked);
    boxes.forEach((checkbox) => { checkbox.checked = shouldSelect; });
  });
  mergeButton.addEventListener("click", async () => {
    const ids = selectedSearchIds();
    if (ids.length < 2) {
      showSearchNotice("Select at least two documents to merge.");
      return;
    }
    const query = new URLSearchParams();
    ids.forEach((id) => query.append("ids", String(id)));
    try {
      await send("DRIVE_DOWNLOAD", { path: `/api/tools/merge-pdf?${query}` });
    } catch (error) {
      showSearchNotice(`Merge failed: ${error.message}`);
    }
  });
  downloadButton.addEventListener("click", async () => {
    const ids = selectedSearchIds();
    if (ids.length !== 1) {
      showSearchNotice("Select exactly one document to download.");
      return;
    }
    const documentId = ids[0];
    try {
      await send("DRIVE_DOWNLOAD", { path: `/api/documents/${documentId}/download` });
    } catch (error) {
      showSearchNotice(`Download failed: ${error.message}`);
    }
  });
  printButton.addEventListener("click", async () => {
    const ids = selectedSearchIds();
    if (!ids.length) {
      showSearchNotice("Select at least one document to print.");
      return;
    }
    let printed = 0;
    for (const documentId of ids) {
      try {
        await send("DRIVE_PRINT", { documentId });
        printed += 1;
      } catch (error) {
        showSearchNotice(`Printed ${printed}; printing document ${documentId} failed: ${error.message}`);
        return;
      }
    }
    showSearchNotice(`${printed} authenticated print job(s) sent to the default printer.`, "status");
  });
  emailButton.addEventListener("click", () => {
    emailControls.hidden = !emailControls.hidden;
    if (!emailControls.hidden) emailRecipient.focus();
  });
  sendEmailButton.addEventListener("click", async () => {
    const ids = selectedSearchIds();
    if (!ids.length || !emailRecipient.value.trim()) {
      showSearchNotice("Select documents and enter a recipient email address.");
      return;
    }
    let sent = 0;
    sendEmailButton.disabled = true;
    sendEmailButton.textContent = "Sending…";
    try {
      for (const documentId of ids) {
        try {
          await send("DRIVE_EMAIL", {
            documentId,
            email: {
              recipient: emailRecipient.value.trim(),
              subject: emailSubject.value.trim() || "DocVault document",
              body: emailBody.value,
            },
          });
          sent += 1;
        } catch (error) {
          showSearchNotice(`Emailed ${sent}; email for document ${documentId} failed: ${error.message}`);
          return;
        }
      }
      showSearchNotice(`${sent} document(s) emailed.`, "status");
      emailControls.hidden = true;
      showEmailSuccess(`${sent} document${sent === 1 ? "" : "s"} sent to ${emailRecipient.value.trim()}.`);
    } finally {
      sendEmailButton.disabled = false;
      sendEmailButton.textContent = "Send email";
    }
  });
  function showEmailSuccess(detail) {
    successToast.querySelector(".success-detail").textContent = detail;
    successToast.hidden = false;
    clearTimeout(successToastTimer);
    successToastTimer = setTimeout(() => {
      successToast.hidden = true;
    }, 5000);
  }
  function showSearchNotice(message, className = "error") {
    searchResults.querySelector(".search-notice")?.remove();
    const notice = element("p", `search-notice ${className}`, message);
    notice.style.margin = "0 0 10px";
    searchResults.prepend(notice);
  }
  function appendChatMessage(message, role) {
    chatMessages.append(element("div", `chat-message ${role}`, message));
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }
  appendChatMessage(
    "Hi! I answer using the documents indexed from your Drive on this computer. Ask what’s available, what a file says, or which documents are expiring.",
    "assistant",
  );
  askButton.addEventListener("click", () => {
    chatOverlay.hidden = false;
    chatInput.focus();
  });
  closeChatButton.addEventListener("click", () => {
    chatOverlay.hidden = true;
  });
  chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = chatInput.value.trim();
    if (!question || chatSubmit.disabled) return;
    appendChatMessage(question, "user");
    chatHistory.push({ role: "user", content: question });
    chatInput.value = "";
    chatSubmit.disabled = true;
    try {
      const result = await send("ASSISTANT_CHAT", {
        question,
        history: chatHistory.slice(-8),
      });
      appendChatMessage(result.answer, "assistant");
      chatHistory.push({ role: "assistant", content: result.answer });
      if (chatHistory.length > 8) chatHistory.splice(0, chatHistory.length - 8);
    } catch (error) {
      appendChatMessage(`I couldn't retrieve that information: ${error.message}`, "assistant");
    } finally {
      chatSubmit.disabled = false;
      chatInput.focus();
    }
  });

  closeButton.addEventListener("click", () => {
    dashboardOverlay.hidden = true;
    collapsedButton.hidden = false;
  });
  collapsedButton.addEventListener("click", () => {
    collapsedButton.hidden = true;
    dashboardOverlay.hidden = false;
    refresh();
  });
  reviewButton.addEventListener("click", () => {
    const reviewSection = body.querySelector("#drive-review-section");
    if (reviewSection) {
      reviewSection.scrollIntoView({ behavior: "smooth", block: "start" });
    } else {
      body.prepend(element("p", "status", "No documents are waiting for review."));
    }
  });

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function send(type, payload = {}) {
    return new Promise((resolve, reject) => {
      chrome.runtime.sendMessage({ type, ...payload }, (response) => {
        const error = chrome.runtime.lastError;
        if (error) {
          reject(new Error(error.message));
        } else if (!response?.ok) {
          reject(new Error(response?.error || "Could not contact DocVault."));
        } else {
          resolve(response.result);
        }
      });
    });
  }

  function closeReview() {
    if (activeReviewId !== null) dismissedReviewIds.add(activeReviewId);
    activeReviewId = null;
    modalOverlay.hidden = true;
    modalOverlay.replaceChildren();
  }

  function closeProcessDialog() {
    activeProcessDialog = false;
    modalOverlay.hidden = true;
    modalOverlay.replaceChildren();
  }

  function confirmSingleFileProcessing(file, triggerButton) {
    activeProcessDialog = true;
    modalOverlay.hidden = false;
    const modal = element("section", "modal");
    modal.setAttribute("role", "alertdialog");
    modal.setAttribute("aria-modal", "true");
    const header = element("header", "modal-head");
    header.append(element("span", "", "Process one document"));
    const content = element("div", "modal-body");
    content.append(
      element("strong", "", file.name || "Selected document"),
      element(
        "p",
        "muted",
        "DocVault will download and classify only this document. Other files in this Drive folder will not be processed.",
      ),
    );
    const footer = element("footer", "modal-foot");
    const cancel = element("button", "", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", closeProcessDialog);
    const process = element("button", "primary", file.document_id ? "Process this document" : "Retry processing");
    process.type = "button";
    process.addEventListener("click", async () => {
      if (process.dataset.completed === "true") {
        closeProcessDialog();
        return;
      }
      process.disabled = true;
      cancel.disabled = true;
      process.textContent = "Processing…";
      triggerButton.disabled = true;
      triggerButton.textContent = "Processing…";
      const progress = element("div", "progress indeterminate");
      progress.append(document.createElement("div"));
      content.append(progress, element("p", "muted", "Processing the selected document…"));
      try {
        const result = file.document_id
          ? await send("DRIVE_REPROCESS", { documentId: file.document_id })
          : await send("DRIVE_RETRY_FILE", { driveFileId: file.drive_file_id });
        if (result.status === "failed") {
          throw new Error(result.error || "DocVault could not process this document. Try again later.");
        }
        progress.remove();
        content.append(element(
          "p",
          "status",
          `Finished processing ${file.name}. Result: ${String(result.status || "complete").replaceAll("_", " ")}.`,
        ));
        process.dataset.completed = "true";
        process.textContent = "Done";
        cancel.hidden = true;
        process.disabled = false;
        triggerButton.disabled = false;
        triggerButton.textContent = "Process again";
        await refresh();
      } catch (error) {
        progress.remove();
        content.append(element("p", "error", `Could not process ${file.name}: ${error.message}`));
        process.textContent = "Try again";
        process.disabled = false;
        cancel.disabled = false;
        triggerButton.disabled = false;
        triggerButton.textContent = "Process again";
      }
    });
    footer.append(cancel, process);
    modal.append(header, content, footer);
    modalOverlay.replaceChildren(modal);
    process.focus();
  }

  async function openReview(item) {
    activeProcessDialog = false;
    activeReviewId = item.id;
    modalOverlay.hidden = false;
    const modal = element("section", "modal");
    const modalHeader = element("header", "modal-head");
    modalHeader.append(element("span", "", "Save document as…"));
    const close = element("button", "", "×");
    close.type = "button";
    close.setAttribute("aria-label", "Close document review");
    close.addEventListener("click", closeReview);
    modalHeader.append(close);

    const content = element("div", "modal-body");
    content.append(element("label", "", "Preview"));
    const previewFrame = element("div", "preview-frame");
    previewFrame.append(element("p", "muted", "Loading document preview…"));
    content.append(previewFrame);

    let revealed = false;
    const revealBtn = element("button", "secondary", "Unmask Aadhaar Preview");
    revealBtn.type = "button";
    revealBtn.hidden = true;
    revealBtn.style.marginTop = "8px";
    revealBtn.style.padding = "7px 12px";
    revealBtn.style.borderRadius = "7px";
    revealBtn.style.border = "1px solid #cbd5e1";
    revealBtn.style.background = "#e5f3f0";
    revealBtn.style.color = "#245a54";
    revealBtn.style.fontWeight = "600";
    revealBtn.style.cursor = "pointer";
    content.append(revealBtn);

    const filenameLabel = element("label", "", "Filename");
    const filename = document.createElement("input");
    filename.value = item.proposed_filename || item.current_filename || "";
    filenameLabel.append(filename);
    content.append(filenameLabel);

    const typeLabel = element("label", "", "Document type");
    const documentType = document.createElement("select");
    const availableTypes = [...new Set(categories.flatMap((value) => value.document_types || []))].sort();
    for (const value of availableTypes) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value.replaceAll("_", " ");
      option.selected = value === item.document_type;
      documentType.append(option);
    }
    typeLabel.append(documentType);
    content.append(typeLabel);

    const categoryLabel = element("label", "", "Category");
    const category = document.createElement("select");
    for (const value of categories) {
      const option = document.createElement("option");
      option.value = value.name;
      option.textContent = value.name;
      option.selected = value.document_types.includes(item.document_type);
      category.append(option);
    }
    categoryLabel.append(category);
    content.append(categoryLabel);
    const customCategory = document.createElement("input");
    customCategory.type = "text";
    customCategory.maxLength = 80;
    customCategory.placeholder = "Enter a new category name";
    customCategory.hidden = true;
    customCategory.setAttribute("aria-label", "New category name");
    const addCategoryOption = document.createElement("option");
    addCategoryOption.value = "__add_category__";
    addCategoryOption.textContent = "Other — add a category";
    category.append(addCategoryOption);
    const categoryForType = (type) => categories.find(
      (value) => value.document_types.includes(type),
    )?.name;
    let selectedTypeCategory = categoryForType(item.document_type);
    documentType.addEventListener("change", () => {
      if (category.value === selectedTypeCategory) {
        selectedTypeCategory = categoryForType(documentType.value);
        if (selectedTypeCategory) category.value = selectedTypeCategory;
      }
    });
    category.addEventListener("change", () => {
      customCategory.hidden = category.value !== "__add_category__";
      if (!customCategory.hidden) customCategory.focus();
    });
    content.append(customCategory);
    const footer = element("footer", "modal-foot");
    const cancel = element("button", "", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", closeReview);
    const save = element("button", "primary", "Save & organize");
    save.type = "button";
    save.addEventListener("click", async () => {
      if (!filename.value.trim()) {
        filename.focus();
        return;
      }
      save.disabled = true;
      save.textContent = "Saving…";
      try {
        let selectedCategory = category.value;
        if (selectedCategory === "__add_category__") {
          const newName = customCategory.value.trim();
          if (!newName) throw new Error("Enter a name for the new category.");
          const created = await send("DRIVE_ADD_CATEGORY", { name: newName });
          categories = created.categories || categories;
          selectedCategory = categories.find(
            (value) => value.name.toLocaleLowerCase() === newName.toLocaleLowerCase(),
          )?.name;
          if (!selectedCategory) throw new Error("DocVault did not return the new category.");
        }
        const result = await send("DRIVE_CORRECT", {
          documentId: item.id,
          correction: {
            filename: filename.value.trim(),
            document_type: documentType.value,
            destination_category: selectedCategory,
          },
        });
        const writeback = result.drive_writeback;
        const outcome = writeback?.status === "failed"
          ? `Saved locally, but Drive organization failed: ${writeback.error || "retry the sync"}`
          : writeback
            ? `Saved as ${filename.value.trim()} in Drive → ${selectedCategory}.`
            : `Saved as ${filename.value.trim()} in DocVault. This folder is read-only; Drive was not moved.`;
        closeReview();
        render(await send("DRIVE_PROGRESS"));
        body.prepend(element("p", `status${writeback?.status === "failed" ? " error" : ""}`, outcome));
        refreshReviews();
      } catch (error) {
        save.disabled = false;
        save.textContent = "Save & organize";
        content.prepend(element("p", "error", error.message));
      }
    });
    footer.append(cancel, save);
    modal.append(modalHeader, content, footer);
    modalOverlay.replaceChildren(modal);

    async function loadReviewPreview(shouldReveal) {
      try {
        const previewData = await send("DRIVE_PREVIEW", { documentId: item.id, reveal: shouldReveal });
        if (activeReviewId !== item.id) return;
        const previewUrl = typeof previewData === "string" ? previewData : previewData?.url;
        const hasAadhaar = typeof previewData === "object" && (previewData?.hasAadhaar || item.document_type === "aadhaar");
        const isMasked = typeof previewData === "object" && previewData?.masked;
        revealed = Boolean(shouldReveal && !isMasked);
        revealBtn.hidden = !hasAadhaar;
        revealBtn.textContent = revealed ? "Hide Aadhaar Preview" : "Unmask Aadhaar Preview";
        const image = document.createElement("img");
        image.alt = "Document preview";
        image.src = previewUrl;
        image.addEventListener("error", () => {
          previewFrame.replaceChildren(element("p", "muted", "The preview could not be displayed."));
        }, { once: true });
        previewFrame.replaceChildren(image);
      } catch (error) {
        if (activeReviewId === item.id) {
          previewFrame.replaceChildren(element("p", "error", `Preview unavailable: ${error.message}`));
        }
      }
    }

    revealBtn.addEventListener("click", () => {
      revealBtn.disabled = true;
      loadReviewPreview(!revealed).finally(() => {
        revealBtn.disabled = false;
      });
    });

    await loadReviewPreview(false);
  }

  function currentFolderId() {
    if (location.hostname !== "drive.google.com") return null;
    return location.pathname.match(/\/folders\/([A-Za-z0-9_-]+)/)?.[1] || null;
  }

  function renderSource(source) {
    const card = element("article", "source");
    card.append(element("strong", "", source.name || "Approved Drive folder"));
    const status = source.sync_status || "waiting";
    const current = source.sync_current_file;
    const active = ["queued", "running"].includes(status);
    let message;
    if (status === "running") {
      message = current
        ? `Processing: ${current}`
        : "Scanning the Drive folder for documents…";
    } else if (status === "queued") {
      message = "Drive sync is queued…";
    } else if (status === "failed" || status === "completed_with_errors") {
      message = source.last_error || "Some Drive files could not be processed.";
    } else if (status === "completed") {
      message = "Drive scan complete.";
    } else {
      message = "Waiting for DocVault's next Drive scan.";
    }
    card.append(element("p", `muted${status === "failed" ? " error" : ""}`, message));

    if (active || Number(source.sync_total) > 0) {
      const total = Number(source.sync_total) || 0;
      const processed = Number(source.sync_processed) || 0;
      const progress = element("div", "progress");
      const fill = document.createElement("div");
      fill.style.width = total ? `${Math.min(100, (processed / total) * 100)}%` : "8%";
      progress.append(fill);
      card.append(progress);
      card.append(element("p", "muted", `${processed} of ${total} files checked`));
    }

    if (source.writeback_enabled) {
      card.append(element("p", "muted", "Drive organization approved: files may be renamed and moved."));
    } else {
      card.append(element("p", "muted", "Read-only: files are classified but remain in their Drive location."));
    }

    const recent = (source.recent_files || []).slice(0, 20);
    if (recent.length) {
      const list = document.createElement("ul");
      list.className = "files";
      for (const file of recent) {
        const result = file.status === "duplicate"
          ? `Duplicate of ${file.matched_filename || "existing document"}`
          : file.writeback_status === "complete"
            ? `Organized${file.matched_document_type ? ` · ${file.matched_document_type}` : ""}: ${file.matched_filename || file.name}`
            : file.writeback_status === "failed"
              ? "Drive update failed; retained for retry"
              : String(file.status || "queued").replaceAll("_", " ");
        const error = file.last_error && (file.status === "failed" || file.writeback_status === "failed")
          ? ` · Error: ${file.last_error}`
          : "";
        const item = document.createElement("li");
        const fileRow = element("div", "file-row");
        fileRow.append(element("span", "", `${file.name}: ${result}${error}`));
        if (
          (file.status === "processed" && file.document_id)
          || (file.status === "failed" && file.drive_file_id)
        ) {
          const reprocess = element(
            "button",
            "",
            file.status === "failed" ? "Retry processing" : "Process again",
          );
          reprocess.type = "button";
          reprocess.addEventListener("click", async () => {
            reprocess.disabled = true;
            reprocess.textContent = "Checking name…";
            try {
              const current = file.document_id
                ? await send("DRIVE_DOCUMENT_INFO", {
                  documentId: file.document_id,
                })
                : await send("DRIVE_FILE_INFO", {
                  driveFileId: file.drive_file_id,
                });
              const currentName = String(current?.name || "").trim();
              if (!currentName) {
                throw new Error("Google Drive did not return the current filename.");
              }
              file.name = currentName;
              confirmSingleFileProcessing(file, reprocess);
            } catch (error) {
              reprocess.disabled = false;
              reprocess.textContent = file.status === "failed" ? "Retry processing" : "Process again";
              body.prepend(element(
                "p",
                "status error",
                `Could not refresh ${file.name} from Drive: ${error.message}`,
              ));
            }
          });
          fileRow.append(reprocess);
        }
        item.append(fileRow);
        list.append(item);
      }
      card.append(list);
    }
    return card;
  }

  function render(data) {
    body.replaceChildren();
    const sources = data.sources || [];
    const folderId = currentFolderId();
    const exact = folderId ? sources.filter((item) => item.folder_id === folderId) : [];
    const visible = exact.length ? exact : sources;
    const active = visible.filter((item) => ["queued", "running"].includes(item.sync_status));

    if (active.length) {
      body.append(element("p", "status", `Processing documents in ${active.length} Drive folder${active.length === 1 ? "" : "s"}…`));
    } else if (!sources.length) {
      body.append(element("p", "status", "No Drive folder is connected yet. Open the DocVault extension button to connect and approve a folder."));
    } else if (folderId && !exact.length) {
      body.append(element("p", "status", "This folder is not a registered source. Showing your DocVault Drive folder status."));
    } else {
      body.append(element("p", "status", "No files are processing right now."));
    }

    for (const source of visible) body.append(renderSource(source));

    const pendingReviews = reviewItems.filter((item) => item.drive_file_id);
    if (pendingReviews.length) {
      const reviewSection = element("section", "source");
      reviewSection.id = "drive-review-section";
      reviewSection.append(element("strong", "", `Human review · ${pendingReviews.length} document${pendingReviews.length === 1 ? "" : "s"}`));
      for (const item of pendingReviews) {
        const card = element("div", "review");
        card.append(element("p", "muted", `${item.current_filename} · Suggested: ${item.document_type || "unclassified"}`));
        const reviewButton = element("button", "", "Review filename & category");
        reviewButton.type = "button";
        reviewButton.addEventListener("click", () => openReview(item));
        card.append(reviewButton);
        reviewSection.append(card);
      }
      body.append(reviewSection);
      const next = pendingReviews.find((item) => !dismissedReviewIds.has(item.id));
      if (next && activeReviewId === null && !activeProcessDialog) {
        window.setTimeout(() => openReview(next), 0);
      }
    }

    const actions = element("div", "actions");
    const syncButton = element("button", "", active.length > 0 ? "Syncing…" : "Sync Drive");
    syncButton.type = "button";
    syncButton.disabled = active.length > 0;
    syncButton.title = active.length > 0
      ? "A Drive sync is already in progress"
      : "Scan the connected Google Drive folder now";
    syncButton.addEventListener("click", async () => {
      syncButton.disabled = true;
      syncButton.textContent = "Starting sync…";
      try {
        await send("DRIVE_SYNC");
        await refresh();
      } catch (error) {
        renderError(error);
      } finally {
        syncButton.disabled = false;
        syncButton.textContent = "Sync Drive";
      }
    });
    const refreshButton = element("button", "secondary", "Refresh status");
    refreshButton.type = "button";
    refreshButton.title = "Reload the latest Drive processing status";
    refreshButton.addEventListener("click", refresh);
    actions.append(syncButton, refreshButton);
    body.append(actions);
    if (!exact.length && folderId && sources.length) {
      body.append(element("p", "muted", "Register this Drive folder from the DocVault extension popup to track its files here."));
    }
  }

  function renderError(error) {
    body.replaceChildren(
      element("p", "status error", `DocVault status unavailable: ${error.message}`),
      element("p", "muted", "Start DocVault and check that the extension's local API address and token are saved."),
    );
  }

  async function refresh() {
    if (location.hostname !== "drive.google.com") return;
    try {
      const [progress, reviews, availableCategories] = await Promise.all([
        send("DRIVE_PROGRESS"),
        send("DRIVE_REVIEW"),
        send("DRIVE_CATEGORIES"),
      ]);
      reviewItems = reviews.items || [];
      categories = availableCategories.categories || [];
      render(progress);
    } catch (error) {
      renderError(error);
    }
  }

  async function refreshReviews() {
    try {
      const result = await send("DRIVE_REVIEW");
      reviewItems = result.items || [];
      render(await send("DRIVE_PROGRESS"));
    } catch (error) {
      renderError(error);
    }
  }

  refresh();
  window.setInterval(refresh, 3000);
})();
