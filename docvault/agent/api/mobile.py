from __future__ import annotations

import json
from fastapi.responses import HTMLResponse

from docvault.agent.core.database import get_connection, row_to_dict
from docvault.agent.core.document_sources import local_only_document_predicate


MOBILE_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no" />
  <meta name="theme-color" content="#0d1b2a" />
  <link rel="icon" type="image/png" href="/mobile/icon-192.png" />
  <title>DocVault</title>
  <style>
    :root {
      --bg: #f8fafc;
      --card-bg: #ffffff;
      --text: #0f172a;
      --muted: #64748b;
      --line: #e2e8f0;
      --primary: #0284c7;
      --primary-dark: #0369a1;
      --green: #059669;
      --amber: #d97706;
      --red: #dc2626;
      --radius: 14px;
      --shadow: 0 4px 16px -2px rgba(15, 23, 42, 0.08);
    }
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    body {
      margin: 0;
      padding: 0 0 90px 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      font-size: 15px;
    }
    header {
      background: linear-gradient(135deg, #0b192c 0%, #1e3a5f 100%);
      color: #fff;
      padding: 16px 18px;
      border-bottom-left-radius: 18px;
      border-bottom-right-radius: 18px;
      box-shadow: 0 6px 20px rgba(11, 25, 44, 0.14);
    }
    .header-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .brand-title {
      font-size: 20px;
      font-weight: 800;
      letter-spacing: -0.3px;
    }
    .header-actions {
      display: flex;
      gap: 8px;
      align-items: center;
    }
    .header-btn {
      background: rgba(255,255,255,0.16);
      color: #fff;
      border: 1px solid rgba(255,255,255,0.26);
      padding: 7px 12px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }
    .container {
      padding: 16px 16px 0 16px;
      max-width: 600px;
      margin: 0 auto;
    }
    .search-box {
      position: relative;
      margin-bottom: 14px;
    }
    .search-input {
      width: 100%;
      padding: 12px 14px 12px 40px;
      font-size: 14px;
      border: 1px solid var(--line);
      border-radius: 12px;
      background: #fff;
      color: var(--text);
      outline: none;
      box-shadow: 0 2px 8px rgba(0,0,0,0.03);
    }
    .search-input:focus {
      border-color: var(--primary);
    }
    .search-icon {
      position: absolute;
      left: 14px;
      top: 50%;
      transform: translateY(-50%);
      color: var(--muted);
      font-size: 15px;
    }
    .category-scroll {
      display: flex;
      gap: 8px;
      overflow-x: auto;
      padding-bottom: 6px;
      scrollbar-width: none;
      margin-bottom: 14px;
    }
    .category-scroll::-webkit-scrollbar { display: none; }
    .cat-chip {
      white-space: nowrap;
      padding: 8px 14px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 600;
      border: 1px solid var(--line);
      background: #fff;
      color: var(--muted);
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 6px;
      transition: all 0.15s ease;
    }
    .cat-chip.active {
      background: var(--primary);
      color: #fff;
      border-color: var(--primary);
    }
    .cat-count {
      font-size: 11px;
      opacity: 0.85;
      background: rgba(0,0,0,0.07);
      padding: 1px 6px;
      border-radius: 10px;
    }
    .cat-chip.active .cat-count {
      background: rgba(255,255,255,0.25);
    }
    .source-tabs {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 6px;
      background: #e2e8f0;
      padding: 4px;
      border-radius: 12px;
      margin-bottom: 12px;
    }
    .source-tab {
      border: none;
      background: transparent;
      color: var(--muted);
      font-size: 12.5px;
      font-weight: 700;
      padding: 8px 6px;
      border-radius: 9px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      transition: all 0.15s ease;
    }
    .source-tab.active {
      background: #ffffff;
      color: var(--text);
      box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
    }
    .badge-drive { background: #e0f2fe; color: #0369a1; }
    .doc-list {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .doc-card {
      background: var(--card-bg);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 13px 14px;
      display: flex;
      align-items: center;
      gap: 12px;
      box-shadow: var(--shadow);
      cursor: pointer;
      transition: transform 0.1s ease, border-color 0.1s ease;
    }
    .doc-card:active {
      transform: scale(0.985);
      border-color: var(--primary);
    }
    .doc-thumb {
      width: 48px;
      height: 48px;
      border-radius: 10px;
      background: #f1f5f9;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 22px;
      flex-shrink: 0;
      border: 1px solid var(--line);
    }
    .doc-info {
      flex: 1;
      min-width: 0;
    }
    .doc-title {
      font-weight: 700;
      font-size: 14px;
      margin-bottom: 4px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .doc-meta {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      font-size: 12px;
      color: var(--muted);
    }
    .badge {
      font-size: 10.5px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 999px;
    }
    .badge-review { background: #fef3c7; color: #b45309; }
    .badge-ok { background: #ecfdf5; color: #047857; }
    .fab-scan {
      position: fixed;
      bottom: 22px;
      left: 50%;
      transform: translateX(-50%);
      background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
      color: #fff;
      padding: 14px 26px;
      border-radius: 999px;
      border: none;
      box-shadow: 0 8px 24px rgba(2, 132, 199, 0.4);
      font-size: 15px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 10px;
      cursor: pointer;
      z-index: 100;
    }
    .fab-scan:active {
      transform: translateX(-50%) scale(0.96);
    }
    .modal-overlay {
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.58);
      backdrop-filter: blur(4px);
      z-index: 200;
      display: none;
      align-items: flex-end;
      justify-content: center;
    }
    .modal-overlay.active { display: flex; }
    .sheet {
      background: #fff;
      width: 100%;
      max-width: 600px;
      max-height: 90vh;
      border-top-left-radius: 22px;
      border-top-right-radius: 22px;
      padding: 18px 20px 24px;
      overflow-y: auto;
      box-shadow: 0 -8px 30px rgba(0,0,0,0.2);
      animation: slideUp 0.22s ease-out;
    }
    @keyframes slideUp {
      from { transform: translateY(100%); }
      to { transform: translateY(0); }
    }
    .sheet-handle {
      width: 40px;
      height: 4px;
      background: #cbd5e1;
      border-radius: 2px;
      margin: 0 auto 14px auto;
    }
    .sheet-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 14px;
    }
    .sheet-title {
      font-size: 17px;
      font-weight: 800;
      color: var(--text);
      word-break: break-word;
    }
    .sheet-close {
      background: #f1f5f9;
      border: none;
      width: 32px;
      height: 32px;
      border-radius: 50%;
      font-size: 16px;
      cursor: pointer;
      flex-shrink: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      color: var(--muted);
    }
    .preview-box {
      width: 100%;
      height: 220px;
      background: #f8fafc;
      border: 1px solid var(--line);
      border-radius: 14px;
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: center;
      margin-bottom: 14px;
    }
    .preview-box img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
    }
    .fields-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 8px;
      margin-bottom: 16px;
    }
    .field-card {
      background: #f8fafc;
      border: 1px solid var(--line);
      border-radius: 10px;
      padding: 8px 10px;
    }
    .field-name {
      font-size: 10.5px;
      text-transform: uppercase;
      font-weight: 700;
      color: var(--muted);
    }
    .field-value {
      font-size: 13px;
      font-weight: 600;
      color: var(--text);
      word-break: break-word;
      margin-top: 2px;
    }
    .form-group {
      margin-bottom: 12px;
    }
    .form-label {
      display: block;
      font-size: 12px;
      font-weight: 700;
      color: var(--text);
      margin-bottom: 5px;
    }
    .form-input, .form-select, .form-textarea {
      width: 100%;
      padding: 11px 12px;
      border: 1px solid var(--line);
      border-radius: 10px;
      font-size: 14px;
      font-family: inherit;
      color: var(--text);
      background: #fff;
      outline: none;
    }
    .form-input:focus, .form-select:focus, .form-textarea:focus {
      border-color: var(--primary);
    }
    .warn-box {
      background: #fffbeb;
      border: 1px solid #fde68a;
      color: #92400e;
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 12.5px;
      margin-bottom: 12px;
    }
    .actions-col {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .actions-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .btn-act {
      width: 100%;
      padding: 12px;
      border-radius: 12px;
      font-size: 14px;
      font-weight: 700;
      border: none;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
    }
    .btn-primary { background: var(--primary); color: #fff; }
    .btn-outline { background: #f8fafc; border: 1px solid var(--line); color: var(--text); }
    .btn-purpose { background: #047857; color: #fff; }
    .toast {
      position: fixed;
      top: 18px;
      left: 50%;
      transform: translateX(-50%);
      background: #0f172a;
      color: #fff;
      padding: 11px 18px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 600;
      box-shadow: 0 8px 24px rgba(0,0,0,0.25);
      z-index: 400;
      display: none;
      align-items: center;
      gap: 8px;
      max-width: 90vw;
    }
    .toast.active { display: flex; }
    .empty-state {
      text-align: center;
      padding: 40px 20px;
      color: var(--muted);
    }
  </style>
</head>
<body>

  <!-- Clean Header -->
  <header>
    <div class="header-top">
      <div class="brand">
        <img src="/mobile/icon.svg" style="width:36px; height:36px; border-radius:10px; display:block;" alt="DocVault" />
        <div class="brand-title">DocVault</div>
      </div>
      <div class="header-actions">
        <button class="header-btn" onclick="openChat()">
          <span>💬</span>
          <span>Assistant</span>
        </button>
        <button class="header-btn" onclick="openEmailSettings()" title="Email Settings">
          <span>⚙️</span>
          <span>Email</span>
        </button>
      </div>
    </div>
  </header>

  <!-- Main View -->
  <div class="container">
    <div class="search-box">
      <span class="search-icon">🔍</span>
      <input type="text" id="searchInput" class="search-input" placeholder="Search documents..." />
    </div>

    <div class="source-tabs" id="sourceTabs">
      <button class="source-tab active" data-src="local">📱 Local (<span id="srcCountLocal">0</span>)</button>
      <button class="source-tab" data-src="drive">☁️ Drive (<span id="srcCountDrive">0</span>)</button>
      <button class="source-tab" data-src="all">All (<span id="srcCountAll">0</span>)</button>
    </div>

    <div id="driveControlBar" style="display:none; background:#eff6ff; border:1px solid #bfdbfe; border-radius:12px; padding:10px 12px; margin-bottom:12px; align-items:center; justify-content:space-between; gap:8px;">
      <div style="min-width:0;">
        <div style="font-size:12.5px; font-weight:700; color:#1e3a8a;" id="mobileDriveStatus">☁️ Google Drive</div>
        <div style="font-size:11.5px; color:#3b82f6;" id="mobileDriveSub">Manage Drive sync independently</div>
      </div>
      <div style="display:flex; gap:6px; flex-shrink:0;">
        <button class="btn-act btn-outline" id="btnMobileDriveConnect" style="display:none; width:auto; padding:7px 10px; font-size:12px;" onclick="connectMobileDrive()">Connect</button>
        <button class="btn-act btn-primary" id="btnMobileDriveSync" style="width:auto; padding:7px 12px; font-size:12px;" onclick="syncMobileDrive()">🔄 Sync</button>
      </div>
    </div>

    <div class="category-scroll" id="catScroll">
      <div class="cat-chip active" data-cat="all">All <span class="cat-count" id="countAll">0</span></div>
      <div class="cat-chip" data-cat="__needs_review__">⏳ Review <span class="cat-count" id="countReview">0</span></div>
      <div class="cat-chip" data-cat="Identity Proofs">🪪 Identity <span class="cat-count" id="countId">0</span></div>
      <div class="cat-chip" data-cat="Education & Marksheets">🎓 Education <span class="cat-count" id="countEdu">0</span></div>
      <div class="cat-chip" data-cat="Bills & Finance">💳 Finance <span class="cat-count" id="countFin">0</span></div>
      <div class="cat-chip" data-cat="Medical & Health">🏥 Medical <span class="cat-count" id="countMed">0</span></div>
      <div class="cat-chip" data-cat="Other Files">📁 Other <span class="cat-count" id="countOth">0</span></div>
    </div>

    <div class="doc-list" id="docList">
      <div class="empty-state">Loading documents...</div>
    </div>
  </div>

  <!-- Floating Camera Scanner Button -->
  <button class="fab-scan" id="btnScan" onclick="triggerScan()">
    <span>📷</span>
    <span>Scan Document</span>
  </button>
  <input type="file" id="cameraInput" accept="image/*,application/pdf" capture="environment" style="display:none;" onchange="handleFileCapture(event)" />

  <!-- Confirm & Save Scanned Document Modal -->
  <div class="modal-overlay" id="saveConfirmModal">
    <div class="sheet">
      <div class="sheet-handle"></div>
      <div class="sheet-header">
        <div class="sheet-title">Save Document</div>
        <button class="sheet-close" onclick="cancelPendingSave()">✕</button>
      </div>

      <div class="preview-box" id="pendingPreviewWrap">
        <img id="pendingPreviewImg" src="" alt="Scanned Document Preview" />
      </div>

      <div class="warn-box" id="pendingDupWarn" style="display:none;"></div>

      <div class="form-group">
        <label class="form-label" for="pendingFileName">File Name</label>
        <input type="text" id="pendingFileName" class="form-input" placeholder="Enter file name" />
      </div>

      <div class="form-group">
        <label class="form-label" for="pendingDocType">Document Type</label>
        <select id="pendingDocType" class="form-select"></select>
      </div>

      <div class="form-group">
        <label class="form-label" for="pendingFolder">Save to Category Folder</label>
        <select id="pendingFolder" class="form-select"></select>
      </div>

      <div class="actions-row" style="margin-top: 14px;">
        <button class="btn-act btn-outline" onclick="cancelPendingSave()">Discard</button>
        <button class="btn-act btn-primary" id="btnConfirmSave" onclick="confirmPendingSave()">Save Document</button>
      </div>
    </div>
  </div>

  <!-- Document Detail Sheet Modal -->
  <div class="modal-overlay" id="detailModal">
    <div class="sheet">
      <div class="sheet-handle"></div>
      <div class="sheet-header">
        <div class="sheet-title" id="sheetDocName">Document Details</div>
        <button class="sheet-close" onclick="closeSheet()">✕</button>
      </div>

      <div class="preview-box" id="sheetPreviewBox" onclick="openFullDocumentViewer()" style="cursor:pointer;">
        <img id="sheetPreviewImg" src="" alt="Document Preview" onerror="handlePreviewError()" />
        <div id="sheetPreviewFallback" style="display:none; padding:18px; text-align:center; color:var(--muted); font-size:13px; line-height:1.4;">
          Preview is unavailable because this file is stored only in Google Drive or its source file was moved/deleted.
        </div>
      </div>

      <button class="btn-act btn-outline" id="btnViewFull" style="margin-bottom:14px;" onclick="openFullDocumentViewer()">
        <span>📖</span>
        <span id="btnViewFullText">View Entire Document</span>
      </button>

      <div class="fields-grid" id="sheetFieldsGrid"></div>

      <div id="sheetReviewBox" style="display:none; background:#fffbeb; border:1px solid #fde68a; border-radius:14px; padding:14px; margin-bottom:14px;">
        <div style="font-size:14px; font-weight:700; color:#92400e; margin-bottom:4px;">⏳ Document Pending Review</div>
        <div id="sheetReviewReason" style="font-size:12px; color:#78350f; margin-bottom:10px; line-height:1.4;">
          Review the preview and details above. Approve if correct, or use Rename / Edit below.
        </div>
        <button class="btn-act btn-purpose" id="btnApproveDoc" onclick="approveCurrentDocument()">
          <span>✅</span>
          <span>Approve &amp; Save</span>
        </button>
      </div>

      <div class="actions-col">
        <button class="btn-act btn-purpose" id="btnPurposeShare" onclick="openPurposeModal()">
          <span>🛡️</span>
          <span>Mask &amp; Watermark Copy (For KYC)</span>
        </button>
        <button class="btn-act btn-primary" id="btnReveal" style="display:none;" onclick="toggleSensitiveReveal()">
          <span>👁️</span>
          <span id="btnRevealText">Unmask Aadhaar Preview</span>
        </button>
        <div class="actions-row">
          <button class="btn-act btn-outline" onclick="openRenameModal()">
            <span>✏️</span>
            <span>Rename / Edit</span>
          </button>
          <button class="btn-act btn-outline" onclick="printCurrentDocument()">
            <span>🖨️</span>
            <span>Print</span>
          </button>
        </div>
        <div class="actions-row">
          <button class="btn-act btn-outline" onclick="openOriginalDocument()">
            <span>⬇️</span>
            <span>Download</span>
          </button>
          <button class="btn-act btn-outline" style="border-color:#0284c7; color:#0284c7;" onclick="startEmailFlow()">
            <span>📧</span>
            <span>Email</span>
          </button>
        </div>
        <button class="btn-act btn-outline" style="border-color:#fecaca; color:#dc2626; background:#fef2f2;" onclick="openDeleteModal()">
          <span>🗑️</span>
          <span>Delete Document</span>
        </button>
      </div>
    </div>
  </div>

  <!-- Full Document Multi-Page Viewer Modal -->
  <div class="modal-overlay" id="fullDocModal">
    <div class="sheet" style="max-height:94vh; height:94vh; display:flex; flex-direction:column; padding:14px;">
      <div class="sheet-handle"></div>
      <div class="sheet-header" style="margin-bottom:10px;">
        <div>
          <div class="sheet-title" id="fullDocTitle" style="font-size:15px;">Document Viewer</div>
          <div id="fullDocSubtitle" style="font-size:12px; color:var(--muted);">Loading pages...</div>
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
          <button class="header-btn" style="background:#eff6ff; color:var(--primary); border:1px solid #bfdbfe; padding:7px 10px;" onclick="openInlineFile()">Open File</button>
          <button class="sheet-close" onclick="closeModal('fullDocModal')">✕</button>
        </div>
      </div>
      <div id="fullDocRevealBar" style="display:none; background:#fffbeb; border:1px solid #fde68a; border-radius:10px; padding:10px 12px; margin-bottom:10px; align-items:center; justify-content:space-between; gap:8px;">
        <span style="font-size:12px; color:#92400e; font-weight:600;">Aadhaar document is masked for privacy.</span>
        <button class="btn-act btn-primary" style="width:auto; padding:6px 12px; font-size:12px;" onclick="revealInFullViewer()">Unmask</button>
      </div>
      <div id="fullDocPages" style="flex:1; overflow-y:auto; background:#e2e8f0; border-radius:12px; padding:10px; display:flex; flex-direction:column; gap:12px;">
        <div style="text-align:center; padding:30px; color:var(--muted); font-size:13px;">Loading pages...</div>
      </div>
    </div>
  </div>

  <!-- Rename / Edit Document Modal -->
  <div class="modal-overlay" id="renameModal">
    <div class="sheet">
      <div class="sheet-handle"></div>
      <div class="sheet-header">
        <div class="sheet-title">Edit Document Details</div>
        <button class="sheet-close" onclick="closeModal('renameModal')">✕</button>
      </div>
      <div class="form-group">
        <label class="form-label" for="renameInput">File Name</label>
        <input type="text" id="renameInput" class="form-input" placeholder="Enter new file name" />
      </div>
      <div class="form-group">
        <label class="form-label" for="renameDocType">Document Type</label>
        <select id="renameDocType" class="form-select"></select>
      </div>
      <div class="actions-row">
        <button class="btn-act btn-outline" onclick="closeModal('renameModal')">Cancel</button>
        <button class="btn-act btn-primary" onclick="submitRename()">Save Changes</button>
      </div>
    </div>
  </div>

  <!-- Delete Confirmation Modal -->
  <div class="modal-overlay" id="deleteModal">
    <div class="sheet">
      <div class="sheet-handle"></div>
      <div class="sheet-header">
        <div class="sheet-title">Delete Document?</div>
        <button class="sheet-close" onclick="closeModal('deleteModal')">✕</button>
      </div>
      <p id="deleteDocPrompt" style="font-size:13.5px; color:var(--muted); margin:0 0 16px 0;">
        Remove this document from DocVault?
      </p>
      <div class="actions-row">
        <button class="btn-act btn-outline" onclick="closeModal('deleteModal')">Cancel</button>
        <button class="btn-act" style="background:#dc2626; color:#fff;" onclick="confirmDeleteDocument()">Delete</button>
      </div>
    </div>
  </div>

  <!-- Purpose Share Modal -->
  <div class="modal-overlay" id="purposeModal">
    <div class="sheet">
      <div class="sheet-handle"></div>
      <div class="sheet-header">
        <div class="sheet-title">Share Protected Copy</div>
        <button class="sheet-close" onclick="closeModal('purposeModal')">✕</button>
      </div>
      <p style="font-size:13px; color:var(--muted); margin:0 0 12px 0;">
        Masks sensitive Aadhaar digits and adds a purpose watermark before downloading.
      </p>
      <div class="quick-chips" style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:12px;">
        <button class="cat-chip" onclick="setPurpose('Bank KYC')">Bank KYC</button>
        <button class="cat-chip" onclick="setPurpose('College Admission')">College Admission</button>
        <button class="cat-chip" onclick="setPurpose('Verification')">Verification</button>
      </div>
      <div class="form-group">
        <label class="form-label" for="purposeInput">Sharing Purpose</label>
        <input type="text" id="purposeInput" class="form-input" value="Bank KYC" placeholder="e.g., Bank KYC, Admission" />
      </div>
      <div class="actions-row">
        <button class="btn-act btn-outline" onclick="closeModal('purposeModal')">Cancel</button>
        <button class="btn-act btn-purpose" onclick="submitPurposeShare()">Download Copy</button>
      </div>
    </div>
  </div>

  <!-- Email Settings Modal -->
  <div class="modal-overlay" id="emailConfigModal">
    <div class="sheet">
      <div class="sheet-handle"></div>
      <div class="sheet-header">
        <div class="sheet-title">Email Settings (SMTP)</div>
        <button class="sheet-close" onclick="closeModal('emailConfigModal')">✕</button>
      </div>
      <p style="font-size:12.5px; color:var(--muted); margin:0 0 12px 0;">
        Configure your email account once to send documents directly (for Gmail, use an App Password).
      </p>
      <div class="form-group">
        <label class="form-label" for="smtpHost">SMTP Server</label>
        <input type="text" id="smtpHost" class="form-input" value="smtp.gmail.com" />
      </div>
      <div class="form-group">
        <label class="form-label" for="smtpPort">SMTP Port</label>
        <input type="number" id="smtpPort" class="form-input" value="587" />
      </div>
      <div class="form-group">
        <label class="form-label" for="smtpSender">Your Email Address</label>
        <input type="email" id="smtpSender" class="form-input" placeholder="you@gmail.com" />
      </div>
      <div class="form-group">
        <label class="form-label" for="smtpPass">App Password</label>
        <input type="password" id="smtpPass" class="form-input" placeholder="16-character App Password" />
      </div>
      <div class="actions-row">
        <button class="btn-act btn-outline" onclick="saveEmailConfig(true)">Test &amp; Save</button>
        <button class="btn-act btn-primary" onclick="saveEmailConfig(false)">Save</button>
      </div>
    </div>
  </div>

  <!-- Send Email Modal -->
  <div class="modal-overlay" id="emailSendModal">
    <div class="sheet">
      <div class="sheet-handle"></div>
      <div class="sheet-header">
        <div class="sheet-title">Send Document via Email</div>
        <button class="sheet-close" onclick="closeModal('emailSendModal')">✕</button>
      </div>
      <div class="form-group">
        <label class="form-label" for="emailRecipient">Recipient Email</label>
        <input type="email" id="emailRecipient" class="form-input" placeholder="recipient@example.com" />
      </div>
      <div class="form-group">
        <label class="form-label" for="emailSubject">Subject</label>
        <input type="text" id="emailSubject" class="form-input" />
      </div>
      <div class="form-group">
        <label class="form-label" for="emailBody">Message</label>
        <textarea id="emailBody" class="form-textarea" rows="3"></textarea>
      </div>
      <div class="actions-row">
        <button class="btn-act btn-outline" onclick="openEmailSettings()">Settings</button>
        <button class="btn-act btn-primary" onclick="submitSendEmail()">Send Now</button>
      </div>
    </div>
  </div>

  <!-- Assistant Chat Sheet Modal -->
  <div class="modal-overlay" id="chatModal">
    <div class="sheet" style="max-height: 90vh; display: flex; flex-direction: column;">
      <div class="sheet-handle"></div>
      <div class="sheet-header">
        <div class="sheet-title">DocVault Assistant</div>
        <button class="sheet-close" onclick="closeChat()">✕</button>
      </div>
      <div class="quick-chips" style="display:flex; gap:6px; overflow-x:auto; padding-bottom:8px; margin-bottom:10px; scrollbar-width:none;">
        <button class="cat-chip" onclick="askPreset('Which documents are expiring soon?')">📅 Expiring Soon</button>
        <button class="cat-chip" onclick="askPreset('What is my PAN number?')">🪪 My PAN</button>
        <button class="cat-chip" onclick="askPreset('What documents need review?')">📋 Needs Review</button>
        <button class="cat-chip" onclick="askPreset('List all my documents')">📁 All Documents</button>
      </div>
      <div id="chatHistory" style="flex:1; overflow-y:auto; min-height:220px; max-height:45vh; padding:12px; background:#f8fafc; border-radius:12px; border:1px solid var(--line); margin-bottom:12px; display:flex; flex-direction:column; gap:8px;">
        <div style="background:#e0f2fe; color:#0369a1; padding:10px 12px; border-radius:10px; font-size:13px; line-height:1.4;">
          Hi! Ask me about your saved documents, ID numbers, upcoming expiry dates, or pending reviews.
        </div>
      </div>
      <div style="display:flex; gap:8px;">
        <input type="text" id="chatInput" placeholder="Ask a question..." style="flex:1; padding:12px; border-radius:10px; border:1px solid var(--line); font-size:14px; outline:none;" onkeydown="if(event.key==='Enter')sendChatMessage()" />
        <button onclick="sendChatMessage()" style="background:var(--primary); color:#fff; border:none; border-radius:10px; padding:0 16px; font-weight:700; cursor:pointer;">Send</button>
      </div>
    </div>
  </div>

  <!-- Toast Notification -->
  <div class="toast" id="toast">
    <span id="toastIcon">⏳</span>
    <span id="toastMsg">Processing...</span>
  </div>

  <script>
    const urlParams = new URLSearchParams(window.location.search);
    const paramToken = urlParams.get('token');
    if (paramToken) {
      localStorage.setItem('docvault_token', paramToken);
    }
    const token = localStorage.getItem('docvault_token') || 'dev-local-token';

    let allDocs = [];
    let currentSource = 'local';
    let currentFilter = 'all';
    let currentDoc = null;
    let currentDocHasAadhaar = false;
    let isRevealed = false;
    let pendingFile = null;
    let pendingPreviewUrl = null;
    let chatMessages = [];
    let pendingEmailSendAfterSave = false;
    let emailPasswordSet = false;

    function showToast(msg, icon = '⏳', duration = 3000) {
      const toast = document.getElementById('toast');
      document.getElementById('toastIcon').textContent = icon;
      document.getElementById('toastMsg').textContent = msg;
      toast.classList.add('active');
      if (duration > 0) {
        setTimeout(() => toast.classList.remove('active'), duration);
      }
    }
    function hideToast() {
      document.getElementById('toast').classList.remove('active');
    }
    function closeModal(id) {
      document.getElementById(id).classList.remove('active');
    }
    function escapeHtml(str) {
      return String(str || '').replace(/[&<>"']/g, s => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
      }[s]));
    }

    async function apiFetch(endpoint, options = {}) {
      const headers = {
        'X-API-Token': token,
        ...(options.headers || {})
      };
      const res = await fetch(endpoint, { ...options, headers });
      if (!res.ok) {
        let detail = `Error ${res.status}`;
        try {
          const errJson = await res.json();
          if (errJson && errJson.detail) detail = errJson.detail;
        } catch (_) {}
        throw new Error(detail);
      }
      return res;
    }

    function triggerScan() {
      document.getElementById('cameraInput').click();
    }

    // Step 1 of Save Flow: Classify first and ask user before saving
    async function handleFileCapture(e) {
      const file = e.target.files[0];
      if (!file) return;
      pendingFile = file;

      showToast('Reading document...', '📷', 0);
      const fd = new FormData();
      fd.append('file', file);

      try {
        const res = await apiFetch('/api/documents/classify', {
          method: 'POST',
          body: fd
        });
        const info = await res.json();
        hideToast();
        openSaveConfirmModal(file, info);
      } catch (err) {
        hideToast();
        // Fallback: still ask user before saving even if preview classification failed
        openSaveConfirmModal(file, {
          filename: file.name,
          proposed_filename: file.name,
          document_type: 'other',
          proposed_folder: 'Other',
          available_document_types: ['aadhaar', 'pan_card', 'passport', 'driving_license', 'hsc_marksheet', 'ssc_marksheet', 'degree_certificate', 'insurance', 'invoice', 'other'],
          available_folders: ['Identity', 'Education', 'Finance', 'Medical', 'Other'],
          duplicate: null
        });
      } finally {
        e.target.value = '';
      }
    }

    function openSaveConfirmModal(file, info) {
      if (pendingPreviewUrl) {
        URL.revokeObjectURL(pendingPreviewUrl);
        pendingPreviewUrl = null;
      }
      const previewWrap = document.getElementById('pendingPreviewWrap');
      if (file.type && file.type.startsWith('image/')) {
        pendingPreviewUrl = URL.createObjectURL(file);
        previewWrap.innerHTML = `<img src="${pendingPreviewUrl}" alt="Scanned Preview" style="max-width:100%; max-height:100%; object-fit:contain;" />`;
      } else {
        previewWrap.innerHTML = `<div style="text-align:center; color:var(--muted); padding:20px;"><div style="font-size:36px;">📄</div><div style="font-size:13px; margin-top:6px;">${escapeHtml(file.name)}</div></div>`;
      }

      document.getElementById('pendingFileName').value = info.proposed_filename || file.name;

      const typeSelect = document.getElementById('pendingDocType');
      const types = info.available_document_types || ['other'];
      typeSelect.innerHTML = types.map(t =>
        `<option value="${escapeHtml(t)}" ${t === info.document_type ? 'selected' : ''}>${escapeHtml(t.replace(/_/g, ' ').replace(/\\b\\w/g, c => c.toUpperCase()))}</option>`
      ).join('');

      const folderSelect = document.getElementById('pendingFolder');
      const folders = info.available_folders || ['Other'];
      folderSelect.innerHTML = folders.map(f =>
        `<option value="${escapeHtml(f)}" ${f === info.proposed_folder ? 'selected' : ''}>${escapeHtml(f)}</option>`
      ).join('');

      const dupEl = document.getElementById('pendingDupWarn');
      if (info.duplicate && info.duplicate.filename) {
        dupEl.style.display = 'block';
        dupEl.textContent = `A copy of this document already exists as "${info.duplicate.filename}". Saving will keep a linked record.`;
      } else {
        dupEl.style.display = 'none';
      }

      document.getElementById('saveConfirmModal').classList.add('active');
    }

    function cancelPendingSave() {
      pendingFile = null;
      if (pendingPreviewUrl) {
        URL.revokeObjectURL(pendingPreviewUrl);
        pendingPreviewUrl = null;
      }
      closeModal('saveConfirmModal');
    }

    async function confirmPendingSave() {
      if (!pendingFile) return;
      const btn = document.getElementById('btnConfirmSave');
      btn.disabled = true;
      showToast('Saving document...', '⏳', 0);

      const fd = new FormData();
      fd.append('file', pendingFile);
      const chosenName = document.getElementById('pendingFileName').value.trim();
      const chosenType = document.getElementById('pendingDocType').value;
      const chosenFolder = document.getElementById('pendingFolder').value;
      if (chosenName) fd.append('filename', chosenName);
      if (chosenType) fd.append('document_type', chosenType);
      if (chosenFolder) fd.append('folder', chosenFolder);

      try {
        const upRes = await apiFetch('/api/documents/upload', {
          method: 'POST',
          body: fd
        });
        const upData = await upRes.json();
        if (upData && upData.document_id) {
          // User explicitly confirmed filename, type, and folder — mark approved so it won't wait in review
          try {
            await apiFetch(`/api/review/${upData.document_id}/approve`, { method: 'POST' });
          } catch (_) {}
        }
        cancelPendingSave();
        showToast('Document saved!', '✅', 3000);
        await loadDocuments();
      } catch (err) {
        showToast('Could not save: ' + err.message, '❌', 3500);
      } finally {
        btn.disabled = false;
      }
    }

    function getDocCategory(type) {
      const t = (type || '').toLowerCase();
      if (t.includes('aadhaar') || t.includes('pan') || t.includes('passport') || t.includes('driving') || t.includes('voter') || t.includes('birth')) {
        return 'Identity Proofs';
      }
      if (t.includes('marksheet') || t.includes('degree') || t.includes('college') || t.includes('certificate') || t.includes('school')) {
        return 'Education & Marksheets';
      }
      if (t.includes('electricity') || t.includes('bill') || t.includes('tax') || t.includes('salary') || t.includes('invoice') || t.includes('bank')) {
        return 'Bills & Finance';
      }
      if (t.includes('medical') || t.includes('prescription') || t.includes('hospital') || t.includes('report') || t.includes('insurance') || t.includes('ayushman')) {
        return 'Medical & Health';
      }
      return 'Other Files';
    }

    async function loadDocuments() {
      try {
        const res = await apiFetch('/api/documents');
        const data = await res.json();
        allDocs = data.documents || [];
        updateCategoryCounts();
        renderDocuments();
      } catch (err) {
        document.getElementById('docList').innerHTML =
          `<div class="empty-state">Unable to load documents.<br><small>${escapeHtml(err.message)}</small></div>`;
      }
    }

    function getSourceFilteredDocs() {
      if (currentSource === 'all') return allDocs;
      return allDocs.filter(d => (d.source || 'local') === currentSource);
    }

    function updateCategoryCounts() {
      let localCount = 0;
      let driveCount = 0;
      allDocs.forEach(d => {
        if ((d.source || 'local') === 'drive') driveCount++;
        else localCount++;
      });
      document.getElementById('srcCountLocal').textContent = localCount;
      document.getElementById('srcCountDrive').textContent = driveCount;
      document.getElementById('srcCountAll').textContent = allDocs.length;

      const scoped = getSourceFilteredDocs();
      const counts = { all: scoped.length, __needs_review__: 0, 'Identity Proofs': 0, 'Education & Marksheets': 0, 'Bills & Finance': 0, 'Medical & Health': 0, 'Other Files': 0 };
      scoped.forEach(d => {
        if (d.status === 'needs_review' || d.status === 'review_recommended') {
          counts.__needs_review__++;
        }
        const cat = getDocCategory(d.document_type);
        if (counts[cat] !== undefined) counts[cat]++;
        else counts['Other Files']++;
      });
      document.getElementById('countAll').textContent = counts.all;
      document.getElementById('countReview').textContent = counts.__needs_review__;
      document.getElementById('countId').textContent = counts['Identity Proofs'];
      document.getElementById('countEdu').textContent = counts['Education & Marksheets'];
      document.getElementById('countFin').textContent = counts['Bills & Finance'];
      document.getElementById('countMed').textContent = counts['Medical & Health'];
      document.getElementById('countOth').textContent = counts['Other Files'];
    }

    function renderDocuments() {
      const query = document.getElementById('searchInput').value.trim().toLowerCase();
      const scoped = getSourceFilteredDocs();
      const filtered = scoped.filter(d => {
        const cat = getDocCategory(d.document_type);
        const isReview = d.status === 'needs_review' || d.status === 'review_recommended';
        const matchCat = currentFilter === 'all' ||
          (currentFilter === '__needs_review__' ? isReview : cat === currentFilter);
        const matchQuery = !query ||
          (d.current_filename || '').toLowerCase().includes(query) ||
          (d.original_filename || '').toLowerCase().includes(query) ||
          (d.document_type || '').toLowerCase().includes(query);
        return matchCat && matchQuery;
      });

      const listEl = document.getElementById('docList');
      if (filtered.length === 0) {
        const emptyMsg = currentSource === 'drive'
          ? 'No Google Drive documents synced yet.'
          : 'No local documents found. Tap Scan Document below to add one.';
        listEl.innerHTML = `<div class="empty-state">${emptyMsg}</div>`;
        return;
      }

      listEl.innerHTML = filtered.map(d => {
        const docCat = getDocCategory(d.document_type);
        const catIcon = docCat.includes('Identity') ? '🪪' : docCat.includes('Education') ? '🎓' : docCat.includes('Finance') ? '💳' : docCat.includes('Medical') ? '🏥' : '📄';
        const prettyType = (d.document_type || 'other').replace(/_/g, ' ').replace(/\\b\\w/g, c => c.toUpperCase());
        const needsReview = d.status === 'needs_review' || d.status === 'review_recommended';
        const badgeHtml = needsReview ? `<span class="badge badge-review">Needs Review</span>` : '';
        const sourceBadge = (d.source || 'local') === 'drive'
          ? `<span class="badge badge-drive">☁️ Google Drive</span>`
          : '';

        return `
          <div class="doc-card" onclick="openDocDetail(${d.id})">
            <div class="doc-thumb">${catIcon}</div>
            <div class="doc-info">
              <div class="doc-title">${escapeHtml(d.current_filename || d.original_filename || 'Document')}</div>
              <div class="doc-meta">
                <span>${escapeHtml(prettyType)}</span>
                ${sourceBadge}
                ${badgeHtml}
              </div>
            </div>
          </div>
        `;
      }).join('');
    }

    async function openDocDetail(id) {
      currentDoc = allDocs.find(d => d.id === id);
      if (!currentDoc) return;

      isRevealed = false;
      currentDocHasAadhaar = false;
      document.getElementById('btnReveal').style.display = 'none';
      document.getElementById('btnRevealText').textContent = 'Unmask Aadhaar Preview';
      document.getElementById('btnViewFullText').textContent = 'View Entire Document';
      document.getElementById('sheetDocName').textContent = currentDoc.current_filename || currentDoc.original_filename || 'Document Details';
      updatePreviewImage();

      const reviewBox = document.getElementById('sheetReviewBox');
      const isReview = currentDoc.status === 'needs_review' || currentDoc.status === 'review_recommended';
      reviewBox.style.display = isReview ? 'block' : 'none';
      if (isReview) {
        const reasonEl = document.getElementById('sheetReviewReason');
        reasonEl.textContent = currentDoc.review_reason
          ? `Reason: ${currentDoc.review_reason}. Tap Approve if right, or Rename / Edit below.`
          : 'Review the preview and details above. Approve if correct, or use Rename / Edit below.';
      }

      const prettyType = (currentDoc.document_type || 'other').replace(/_/g, ' ').replace(/\\b\\w/g, c => c.toUpperCase());
      const grid = document.getElementById('sheetFieldsGrid');
      const fallbackCards = [
        `<div class="field-card"><div class="field-name">Document Type</div><div class="field-value">${escapeHtml(prettyType)}</div></div>`
      ];
      if (currentDoc.expiry_date) {
        fallbackCards.push(`<div class="field-card"><div class="field-name">Expiry Date</div><div class="field-value">${escapeHtml(currentDoc.expiry_date)}</div></div>`);
      }
      grid.innerHTML = fallbackCards.join('');
      document.getElementById('detailModal').classList.add('active');

      const docId = currentDoc.id;
      const [metaRes, pageRes, provRes] = await Promise.allSettled([
        apiFetch(`/api/documents/${docId}`).then(r => r.json()),
        apiFetch(`/api/documents/${docId}/pages`).then(r => r.json()),
        apiFetch(`/api/documents/${docId}/provenance`).then(r => r.json()),
      ]);
      if (!currentDoc || currentDoc.id !== docId) return;

      if (metaRes.status === 'fulfilled' && metaRes.value && metaRes.value.contains_aadhaar) {
        currentDocHasAadhaar = true;
        document.getElementById('btnReveal').style.display = 'flex';
      }
      if (pageRes.status === 'fulfilled' && pageRes.value && pageRes.value.page_count > 1) {
        document.getElementById('btnViewFullText').textContent = `View Entire Document (${pageRes.value.page_count} pages)`;
      }
      if (provRes.status === 'fulfilled' && provRes.value) {
        const fields = (provRes.value.fields || []).filter(f => f.field_value);
        if (fields.length > 0) {
          grid.innerHTML = fields.slice(0, 6).map(f => `
            <div class="field-card">
              <div class="field-name">${escapeHtml((f.field_name || '').split('_').join(' '))}</div>
              <div class="field-value">${escapeHtml(f.field_value)}</div>
            </div>
          `).join('');
        }
      }
    }

    function updatePreviewImage() {
      if (!currentDoc) return;
      const revealParam = isRevealed ? 'true' : 'false';
      const img = document.getElementById('sheetPreviewImg');
      const fb = document.getElementById('sheetPreviewFallback');
      fb.style.display = 'none';
      img.style.display = 'block';
      img.src =
        `/api/documents/${currentDoc.id}/preview?reveal=${revealParam}&compact=1&token=${encodeURIComponent(token)}`;
    }

    function handlePreviewError() {
      document.getElementById('sheetPreviewImg').style.display = 'none';
      document.getElementById('sheetPreviewFallback').style.display = 'block';
    }

    function toggleSensitiveReveal() {
      isRevealed = !isRevealed;
      document.getElementById('btnRevealText').textContent = isRevealed ? 'Hide Aadhaar Preview' : 'Unmask Aadhaar Preview';
      updatePreviewImage();
    }

    async function openFullDocumentViewer() {
      if (!currentDoc) return;
      document.getElementById('fullDocTitle').textContent =
        currentDoc.current_filename || currentDoc.original_filename || 'Document Viewer';
      document.getElementById('fullDocSubtitle').textContent = 'Loading pages...';
      document.getElementById('fullDocPages').innerHTML =
        `<div style="text-align:center; padding:30px; color:var(--muted); font-size:13px;">Loading pages...</div>`;
      document.getElementById('fullDocRevealBar').style.display =
        (currentDocHasAadhaar && !isRevealed) ? 'flex' : 'none';
      document.getElementById('fullDocModal').classList.add('active');
      await renderFullDocumentPages();
    }

    async function renderFullDocumentPages() {
      if (!currentDoc) return;
      const pagesEl = document.getElementById('fullDocPages');
      const revealParam = isRevealed ? 'true' : 'false';
      document.getElementById('fullDocRevealBar').style.display =
        (currentDocHasAadhaar && !isRevealed) ? 'flex' : 'none';

      if (currentDocHasAadhaar && !isRevealed) {
        document.getElementById('fullDocSubtitle').textContent = 'Protected preview';
        pagesEl.innerHTML = `<div style="background:#fff; border-radius:10px; padding:24px; text-align:center; color:var(--muted); font-size:13px;">Tap <b>Unmask</b> above to display Aadhaar document pages.</div>`;
        return;
      }

      try {
        const res = await apiFetch(`/api/documents/${currentDoc.id}/pages`);
        const info = await res.json();
        const count = Math.max(1, info.page_count || 1);
        document.getElementById('fullDocSubtitle').textContent = count === 1 ? '1 page' : `${count} pages`;
        let html = '';
        for (let i = 0; i < count; i++) {
          const src = `/api/documents/${currentDoc.id}/preview?page=${i}&reveal=${revealParam}&token=${encodeURIComponent(token)}`;
          html += `
            <div style="background:#fff; border-radius:10px; overflow:hidden; box-shadow:0 2px 6px rgba(0,0,0,0.08);">
              <div style="font-size:11px; color:var(--muted); padding:6px 10px; background:#f8fafc; border-bottom:1px solid var(--line); font-weight:600;">Page ${i + 1} of ${count}</div>
              <img src="${src}" alt="Page ${i + 1}" style="width:100%; height:auto; display:block;" />
            </div>
          `;
        }
        pagesEl.innerHTML = html;
      } catch (err) {
        document.getElementById('fullDocSubtitle').textContent = 'Could not load pages';
        pagesEl.innerHTML = `<div style="background:#fff; border-radius:10px; padding:20px; text-align:center; color:#b91c1c; font-size:13px;">${escapeHtml(err.message)}<br/><br/><button class="btn-act btn-outline" onclick="openInlineFile()">Try Opening Original File</button></div>`;
      }
    }

    async function revealInFullViewer() {
      isRevealed = true;
      document.getElementById('btnRevealText').textContent = 'Hide Aadhaar Preview';
      updatePreviewImage();
      await renderFullDocumentPages();
    }

    function openInlineFile() {
      if (!currentDoc) return;
      window.open(`/api/documents/${currentDoc.id}/view?token=${encodeURIComponent(token)}`, '_blank');
    }

    async function approveCurrentDocument() {
      if (!currentDoc) return;
      const btn = document.getElementById('btnApproveDoc');
      btn.disabled = true;
      showToast('Approving & moving to vault...', '⏳', 0);
      try {
        await apiFetch(`/api/review/${currentDoc.id}/approve`, { method: 'POST' });
        document.getElementById('sheetReviewBox').style.display = 'none';
        showToast('Document approved and saved!', '✅', 3000);
        await loadDocuments();
        const updated = allDocs.find(d => d.id === currentDoc.id);
        if (updated) {
          currentDoc = updated;
          document.getElementById('sheetDocName').textContent = updated.current_filename || updated.original_filename || 'Document Details';
        }
      } catch (err) {
        showToast(err.message, '❌', 4000);
      } finally {
        btn.disabled = false;
      }
    }

    function openRenameModal() {
      if (!currentDoc) return;
      document.getElementById('renameInput').value = currentDoc.current_filename || currentDoc.original_filename || '';
      const baseTypes = [
        'aadhaar', 'pan_card', 'passport', 'driving_license', 'voter_id',
        'hsc_marksheet', 'ssc_marksheet', 'degree_certificate', 'college_identity_card',
        'insurance', 'invoice', 'electricity_bill', 'salary_slip', 'tax_receipt',
        'medical_prescription', 'hospital_report', 'other'
      ];
      if (currentDoc.document_type && !baseTypes.includes(currentDoc.document_type)) {
        baseTypes.unshift(currentDoc.document_type);
      }
      const sel = document.getElementById('renameDocType');
      sel.innerHTML = baseTypes.map(t =>
        `<option value="${escapeHtml(t)}" ${t === currentDoc.document_type ? 'selected' : ''}>${escapeHtml(t.replace(/_/g, ' ').replace(/\\b\\w/g, c => c.toUpperCase()))}</option>`
      ).join('');
      document.getElementById('renameModal').classList.add('active');
    }

    async function submitRename() {
      if (!currentDoc) return;
      const newName = document.getElementById('renameInput').value.trim();
      const newType = document.getElementById('renameDocType').value;
      if (!newName) {
        showToast('Enter a valid file name', '⚠️', 2500);
        return;
      }
      showToast('Saving changes...', '✏️', 0);
      try {
        const payload = { filename: newName };
        if (newType && newType !== currentDoc.document_type) {
          payload.document_type = newType;
        }
        await apiFetch(`/api/review/${currentDoc.id}/correct`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        closeModal('renameModal');
        document.getElementById('sheetDocName').textContent = newName;
        document.getElementById('sheetReviewBox').style.display = 'none';
        showToast('Changes saved to vault!', '✅', 3000);
        await loadDocuments();
        const updated = allDocs.find(d => d.id === currentDoc.id);
        if (updated) currentDoc = updated;
      } catch (err) {
        showToast(err.message, '❌', 3500);
      }
    }

    async function printCurrentDocument() {
      if (!currentDoc) return;
      showToast('Preparing print copy...', '🖨️', 0);
      try {
        const res = await apiFetch(`/api/documents/${currentDoc.id}/print?download=true`, { method: 'POST' });
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const w = window.open(url, '_blank');
        if (!w) {
          const a = document.createElement('a');
          a.href = url;
          a.download = `print_${currentDoc.current_filename || 'document'}.pdf`;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
        }
        showToast('Print PDF ready!', '✅', 3000);
      } catch (err) {
        showToast(err.message, '❌', 3500);
      }
    }

    function openDeleteModal() {
      if (!currentDoc) return;
      const name = currentDoc.current_filename || currentDoc.original_filename || 'this document';
      document.getElementById('deleteDocPrompt').textContent =
        `Are you sure you want to delete "${name}" from DocVault?`;
      document.getElementById('deleteModal').classList.add('active');
    }

    async function confirmDeleteDocument() {
      if (!currentDoc) return;
      const delId = currentDoc.id;
      showToast('Deleting document...', '🗑️', 0);
      try {
        await apiFetch(`/api/documents/${delId}`, { method: 'DELETE' });
        closeModal('deleteModal');
        closeSheet();
        showToast('Document deleted', '✅', 3000);
        await loadDocuments();
      } catch (err) {
        showToast(err.message, '❌', 3500);
      }
    }

    function closeSheet() {
      closeModal('detailModal');
      currentDoc = null;
    }

    function openPurposeModal() {
      if (!currentDoc) return;
      document.getElementById('purposeModal').classList.add('active');
    }
    function setPurpose(val) {
      document.getElementById('purposeInput').value = val;
    }

    async function submitPurposeShare() {
      if (!currentDoc) return;
      const purpose = document.getElementById('purposeInput').value.trim();
      if (!purpose) {
        showToast('Please enter a sharing purpose', '⚠️', 2500);
        return;
      }
      closeModal('purposeModal');
      showToast('Creating protected copy...', '🛡️', 0);
      try {
        const res = await apiFetch(`/api/documents/${currentDoc.id}/purpose-share`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ purpose })
        });
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${currentDoc.current_filename || 'document'}_${purpose}.pdf`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
        showToast('Protected copy downloaded!', '✅', 3000);
      } catch (err) {
        showToast(err.message, '❌', 3500);
      }
    }

    function openOriginalDocument() {
      if (!currentDoc) return;
      window.open(`/api/documents/${currentDoc.id}/download?token=${encodeURIComponent(token)}`, '_blank');
    }

    async function openEmailSettings(afterSaveOpenSend = false) {
      pendingEmailSendAfterSave = afterSaveOpenSend;
      try {
        const res = await apiFetch('/api/email/config');
        const cfg = await res.json();
        if (cfg.smtp_host) document.getElementById('smtpHost').value = cfg.smtp_host;
        if (cfg.smtp_port) document.getElementById('smtpPort').value = cfg.smtp_port;
        if (cfg.sender) document.getElementById('smtpSender').value = cfg.sender;
        emailPasswordSet = Boolean(cfg.smtp_password_set);
        document.getElementById('smtpPass').placeholder = emailPasswordSet
          ? 'Saved (leave blank to keep)'
          : '16-character Gmail App Password';
      } catch (_) {}
      document.getElementById('emailConfigModal').classList.add('active');
    }

    async function saveEmailConfig(runTest) {
      const host = document.getElementById('smtpHost').value.trim();
      const port = parseInt(document.getElementById('smtpPort').value || '587', 10);
      const sender = document.getElementById('smtpSender').value.trim();
      let password = document.getElementById('smtpPass').value.trim();
      if (host.toLowerCase().includes('gmail.com')) {
        password = password.replace(/\\s+/g, '');
      }
      if (!host || !sender) {
        showToast('Enter SMTP server and your email address', '⚠️', 3000);
        return;
      }
      if (!password && !emailPasswordSet) {
        showToast('Enter your 16-character Gmail App Password', '⚠️', 3500);
        return;
      }
      showToast('Saving email settings...', '📧', 0);
      try {
        await apiFetch('/api/email/config', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            smtp_host: host,
            smtp_port: port,
            smtp_username: sender,
            smtp_password: password,
            sender: sender,
            starttls: port !== 465
          })
        });
        emailPasswordSet = Boolean(password) || emailPasswordSet;
        if (runTest) {
          showToast('Testing SMTP connection...', '⏳', 0);
          await apiFetch('/api/email/test', { method: 'POST' });
        }
        closeModal('emailConfigModal');
        showToast(runTest ? 'Email connected & saved!' : 'Email settings saved!', '✅', 3000);
        if (pendingEmailSendAfterSave && currentDoc) {
          pendingEmailSendAfterSave = false;
          openSendEmailModal();
        }
      } catch (err) {
        showToast(err.message, '❌', 4000);
      }
    }

    async function startEmailFlow() {
      if (!currentDoc) return;
      try {
        const res = await apiFetch('/api/email/config');
        const cfg = await res.json();
        if (!cfg.configured || (cfg.smtp_username && !cfg.smtp_password_set)) {
          showToast('Enter your Gmail App Password to send emails', '📧', 3500);
          await openEmailSettings(true);
          return;
        }
        openSendEmailModal();
      } catch (err) {
        showToast(err.message, '❌', 3500);
      }
    }

    function openSendEmailModal() {
      if (!currentDoc) return;
      const name = currentDoc.current_filename || currentDoc.original_filename || 'document';
      document.getElementById('emailSubject').value = `DocVault Document: ${name}`;
      document.getElementById('emailBody').value = `Please find attached: ${name}`;
      document.getElementById('emailSendModal').classList.add('active');
    }

    async function submitSendEmail() {
      if (!currentDoc) return;
      const recipient = document.getElementById('emailRecipient').value.trim();
      const subject = document.getElementById('emailSubject').value.trim();
      const body = document.getElementById('emailBody').value;
      if (!recipient) {
        showToast('Enter a recipient email address', '⚠️', 2500);
        return;
      }
      showToast('Sending email...', '📧', 0);
      try {
        await apiFetch(`/api/email/send/${currentDoc.id}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ recipient, subject, body })
        });
        closeModal('emailSendModal');
        showToast(`Email sent to ${recipient}!`, '✅', 3500);
      } catch (err) {
        showToast(err.message, '❌', 4500);
      }
    }

    document.querySelectorAll('.source-tab[data-src]').forEach(tab => {
      tab.addEventListener('click', () => {
        document.querySelectorAll('.source-tab[data-src]').forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        currentSource = tab.getAttribute('data-src');
        const driveBar = document.getElementById('driveControlBar');
        driveBar.style.display = currentSource === 'drive' ? 'flex' : 'none';
        if (currentSource === 'drive') {
          loadMobileDriveStatus();
        }
        updateCategoryCounts();
        renderDocuments();
      });
    });

    async function loadMobileDriveStatus() {
      try {
        const res = await apiFetch('/api/drive/status');
        const d = await res.json();
        document.getElementById('mobileDriveStatus').textContent =
          d.connected ? '☁️ Google Drive Connected' : '☁️ Google Drive Not Connected';
        const srcCount = (d.sources || []).length;
        document.getElementById('mobileDriveSub').textContent =
          srcCount > 0 ? `${srcCount} folder source(s) configured` : 'No Drive folders added yet';
        document.getElementById('btnMobileDriveConnect').style.display = d.connected ? 'none' : 'inline-flex';
      } catch (_) {}
    }

    async function connectMobileDrive() {
      showToast('Opening Google sign-in on host...', '☁️', 0);
      try {
        await apiFetch('/api/drive/connect', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: '{}'
        });
        showToast('Google Drive connected!', '✅', 3000);
        await loadMobileDriveStatus();
      } catch (err) {
        showToast(err.message, '❌', 3500);
      }
    }

    async function syncMobileDrive() {
      const btn = document.getElementById('btnMobileDriveSync');
      btn.disabled = true;
      showToast('Syncing Google Drive...', '🔄', 0);
      try {
        await apiFetch('/api/drive/sync', { method: 'POST' });
        await loadDocuments();
        await loadMobileDriveStatus();
        showToast('Google Drive synced!', '✅', 3000);
      } catch (err) {
        showToast(err.message, '❌', 3500);
      } finally {
        btn.disabled = false;
      }
    }

    document.querySelectorAll('.cat-chip[data-cat]').forEach(chip => {
      chip.addEventListener('click', () => {
        document.querySelectorAll('.cat-chip[data-cat]').forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
        currentFilter = chip.getAttribute('data-cat');
        renderDocuments();
      });
    });

    document.getElementById('searchInput').addEventListener('input', renderDocuments);

    function openChat() {
      document.getElementById('chatModal').classList.add('active');
    }
    function closeChat() {
      closeModal('chatModal');
    }
    function askPreset(q) {
      document.getElementById('chatInput').value = q;
      sendChatMessage();
    }

    async function sendChatMessage() {
      const input = document.getElementById('chatInput');
      const q = input.value.trim();
      if (!q) return;
      input.value = '';

      const historyEl = document.getElementById('chatHistory');
      historyEl.innerHTML += `<div style="align-self:flex-end; background:#0284c7; color:#fff; padding:8px 12px; border-radius:10px; font-size:13px; max-width:85%;">${escapeHtml(q)}</div>`;
      historyEl.scrollTop = historyEl.scrollHeight;

      historyEl.innerHTML += `<div id="typingIndicator" style="align-self:flex-start; color:#64748b; font-size:12px; padding:4px 8px;">Checking your documents...</div>`;
      historyEl.scrollTop = historyEl.scrollHeight;

      try {
        const res = await apiFetch('/api/assistant/chat', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({
            question: q,
            history: chatMessages.slice(-8),
            include_local: true
          })
        });
        const data = await res.json();
        document.getElementById('typingIndicator')?.remove();
        const answerText = data.answer || 'No response received.';
        chatMessages.push({ role: 'user', content: q });
        chatMessages.push({ role: 'assistant', content: answerText });
        const formatted = escapeHtml(answerText).split('\\n').join('<br/>');
        historyEl.innerHTML += `<div style="align-self:flex-start; background:#fff; border:1px solid #e2e8f0; color:#0f172a; padding:10px 12px; border-radius:10px; font-size:13px; max-width:88%; line-height:1.45;">${formatted}</div>`;
        historyEl.scrollTop = historyEl.scrollHeight;
      } catch (err) {
        document.getElementById('typingIndicator')?.remove();
        historyEl.innerHTML += `<div style="align-self:flex-start; background:#fee2e2; color:#b91c1c; padding:8px 12px; border-radius:10px; font-size:12px;">${escapeHtml(err.message)}</div>`;
      }
    }

    try {
      updateCategoryCounts();
      renderDocuments();
      if (urlParams.get('doc_id')) {
        openDocDetail(parseInt(urlParams.get('doc_id'), 10));
      }
    } catch (_) {}

    if (allDocs.length === 0 || allDocs.length >= 200) {
      loadDocuments();
    }
  </script>
</body>
</html>
"""


def mobile_response() -> HTMLResponse:
    try:
        local_expr = local_only_document_predicate("documents")
        with get_connection() as conn:
            docs = [
                row_to_dict(r)
                for r in conn.execute(
                    f"SELECT documents.*, CASE WHEN ({local_expr}) THEN 'local' ELSE 'drive' END AS source "
                    "FROM documents ORDER BY COALESCE(processed_at, modified_at, created_at) DESC LIMIT 200"
                ).fetchall()
            ]
        docs_json = json.dumps(docs)
        html = MOBILE_HTML.replace("let allDocs = [];", f"let allDocs = {docs_json};")
        return HTMLResponse(content=html, media_type="text/html")
    except Exception:
        return HTMLResponse(content=MOBILE_HTML, media_type="text/html")
