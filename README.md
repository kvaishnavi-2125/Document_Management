# DocVault

DocVault is a local document-intelligence agent for Windows 10/11 and Python 3.12. It watches only folders explicitly approved by the user, processes PDFs, images, DOCX, HTML, and text files locally, classifies documents with explainable rules, extracts fields, safely renames/routes files, stores metadata in SQLite, exposes FTS5 search, and serves a local FastAPI API.

This build covers the local document workflow, desktop review UI, Windows WIA scanning, and optional Google Drive import with per-source write-back. Email intake/actions, correction-driven keyword learning, Windows notifications, weekly digests, masked Aadhaar previews, DPAPI-backed encryption at rest, dry-run organization, and PDF merging are also implemented. Chrome extensions and remote generative AI are not implemented.

## Implemented Stages

Stage A: project scaffold, requirements, YAML config, SQLite schema, structured rotating logs, retry/hash/audit utilities, sample dataset folders.

Stage B: watchdog folder watcher, stable-file detection, SHA-256 deduplication, queue, worker, retries, failed-file handling, and self-written-file protection.

Stage C: PDF preprocessing with PyMuPDF, DOCX/HTML/text extraction, image preprocessing, PaddleOCR wrapper with local fallback for simulation sidecars.

Stage D: YAML-driven rule classifier, regex/keyword/field/validation scoring, field extraction, validators, confidence scoring, and GREEN/YELLOW/RED decision engine.

Stage E: smart naming, routing, tags, safe move/rename, audit log, and audit-backed revert.

Stage F: Windows WIA scan-to-classification, simulator, scanner-reported DPI and pixel dimensions, DPI-aware size measurement, ID-1/A4/A5 classification, and size evidence in classification scores.

Stage G: SQLite FTS5 search, filters, review queue, correction storage, and feedback table.

Stage H: FastAPI, token authentication, documents/search/review/status/revert endpoints, and SSE events endpoint.

Stage I: Flutter Windows desktop app with local-folder setup, rendered document previews, document/review workflows, and a physical scanner workflow with an optional scanner-site location tag.

The DocVault launcher icon is shared across the Flutter UI and Windows, Android, and iOS app assets. Regenerate platform icon files with `scripts\generate_app_icon.ps1`.

Stage J: recursive folder monitoring, bounded multi-file imports, local expiry reminders, optional extractive or local Ollama-assisted document retrieval, and document print/download/metadata/archive exports.

Stage K: upload size and batch limits, constant-time API token comparison, loopback-by-default binding, and a non-default token requirement when binding beyond localhost.

Stage L: synthetic classifier evaluation (`python scripts\evaluate_synthetic.py`), local labeled-CSV ablation/error-rate evaluation (`python scripts\evaluate_dataset.py`), and regression tests that do not scan approved user folders.

Stage M: optional Google Drive source approval and polling sync. Drive files are downloaded locally, then processed by the same OCR, classification, review, search, and export pipeline as local files.

Stage N: opt-in Google Drive rename/move write-back, IMAP attachment intake, TLS-protected SMTP sending, explicit automatic email rules, Windows reminder notifications, weekly digests, and DPAPI-protected credentials.

Stage O: correction-driven keyword learning, Aadhaar-masked text and previews with audited reveal, DPAPI-encrypted local database and managed files, dry-run organization previews, and PDF/image merge-to-PDF.

## Phase 5–11 Coverage

5. Folder management: approve, pause, resume, remove, prevent overlapping roots, and opt into recursive watching per folder.
6. Import modes: upload one file or bounded batches for immediate processing or deferred inbox processing.
7. Expiry notifications: create local reminders from expiry dates, show due reminders in the desktop app, and complete or dismiss them.
8. Optional local RAG: retrieve and cite local OCR excerpts; optionally generate an answer with a loopback-only Ollama endpoint.
9. Document actions: PDF/image prints are sent through the Windows default handler as copies visibly marked with the document ID and full SHA-256; download originals, export selected documents as ZIP, merge selected PDFs/images, and export metadata as CSV.
10. Security: loopback default, strong token requirement for non-loopback binding, constant-time token comparison, bounded uploads, safe archive names, spreadsheet-formula escaping, default Aadhaar masking, and Windows DPAPI encryption for the local database, managed document files, OAuth tokens, and email credentials.
11. Evaluation: synthetic classifier metrics plus isolated database, import, reminder, export, security, and processing regression tests.
12. Operations: preview organization of an approved folder without changing source files; corrections train category keywords after the same terms appear in at least two distinct corrected documents.

## Windows Setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set a local token:

```text
DOCVAULT_API_TOKEN=change-me-local-token
```

The development token is accepted only for loopback use. Before setting `DOCVAULT_HOST` to a non-loopback address, set a unique high-entropy `DOCVAULT_API_TOKEN` of at least 32 characters. `DOCVAULT_MAX_UPLOAD_BYTES` adjusts the per-file limit (default 50 MiB); multi-file imports are capped at 25 files and 100 MiB total. The Flutter **Document assistant** provides a conversational RAG interface over locally indexed OCR text. Enable local retrieval with `DOCVAULT_LOCAL_ASSISTANT_ENABLED=true`; it returns matching excerpts and citations without sending document contents to an external service. For generated natural-language answers, additionally set `DOCVAULT_LOCAL_GENERATION_ENABLED=true` and run a local Ollama model at `DOCVAULT_LOCAL_MODEL_URL` (default `http://127.0.0.1:11434/api/generate`). Remote model URLs are rejected. If generation is not enabled, the assistant responds with retrieved excerpts and source citations without generating or inferring facts. Restart DocVault after changing `.env`.

PaddleOCR is large and may download OCR models on first use. If PaddleOCR cannot initialize, scanned documents use the Tesseract fallback, which now selects from language packs actually installed in Tesseract. The `pytesseract` Python wrapper is installed by `requirements.txt`, but the Tesseract executable and language data must also be installed; set `TESSERACT_CMD` to the executable's full path if it is not found automatically. Install `hin.traineddata` in Tesseract's `tessdata` directory to OCR Hindi text. Without a usable OCR engine/language pack, scanned documents have little classification evidence and will correctly be sent to review as RED. Digital PDFs and simulation sidecar text files can still be processed without an OCR engine.

When a file is selected in the Flutter app, DocVault classifies it before saving and shows a rendered preview, suggested document type, classifier confidence, matched signals, and filename. The user can correct the document type and filename, then must choose an existing save location. A confirmed upload is saved directly in that chosen folder, never under `data\organized`, and is marked approved without a second review queue. The original classifier confidence and decision are retained for transparency; the UI labels the document as confirmed by the user. Exact duplicate files are identified before upload and can be opened instead of stored again. The preview-classification request uses a temporary file that is deleted when the request finishes; it does not create a document record or retain the selected file. Automated folder-watch and non-confirmed API/import workflows continue to use confidence-based review routing.

## Optional Google Drive Setup

Google Drive support is local-first. DocVault downloads supported files from approved Drive folders to `data\drive_imports` and processes them locally. The OAuth consent requests the full Drive file scope because write-back is supported; write-back remains disabled per source unless you explicitly enable it.

1. Install dependencies:

```powershell
.\.venv\Scripts\activate
pip install -r requirements.txt
```

2. In Google Cloud Console, create/select a project, enable the **Google Drive API**, configure the OAuth consent screen, add your Google account as a test user if the app is in testing, then create an OAuth client ID of type **Desktop app** and download its JSON file.
3. Save that file as:

```text
config\google_credentials.json
```

4. Start DocVault and open **Watched folders > Google Drive > Connect Drive**. Complete sign-in with the Google account that can access the target folder and approve the requested Drive file access. This app requests full Drive file scope for the optional write-back feature; disabling write-back does not narrow the OAuth scope already granted. Disconnect/revoke access in your Google Account if you want to remove DocVault's authorization.
5. Paste a Google Drive folder URL or folder ID, click **Add Drive Folder**, then click **Sync**.

The URL can be copied from the Drive folder, for example `https://drive.google.com/drive/folders/FOLDER_ID`. The authenticated account must have access to that folder. The sync reads files from the approved folder and downloads/processes them locally. If write-back is wanted, enable **Drive write-back** on that source only after reviewing the confirmation; processed or approved imports can then be renamed and moved into category subfolders in Drive. New category folders created by DocVault are marked and skipped during recursive imports. Duplicate detection compares the downloaded file's SHA-256 with documents already in the local library, so the filename does not matter. Use **View file results** on the source card to see each synced filename and, for duplicates, the matching library filename. This guarantees detection for byte-identical files; files that only look alike but have different bytes (for example, re-exported PDFs with different metadata) are not treated as exact duplicates.

Native Google Docs, Sheets, Slides, and Drawings are exported as PDF before local processing. Supported PDF, image, DOCX, HTML, and TXT files are downloaded directly.

## Run

Initialize the database:

```powershell
python scripts\init_db.py
```

Start the full development app with one command. The launcher requires Python 3.12, prefers a matching project virtual environment, and uses `py -3.12` when the active interpreter is older:

```powershell
python run.py
```

This checks the Python environment, starts the backend, waits for health, and opens the Flutter Windows app.
If Flutter is not on `PATH`, the launcher checks `C:\src\flutter` and `FLUTTER_ROOT`; set `DOCVAULT_FLUTTER` to the full `flutter.bat` path to override discovery.

You can still start the old temporary desktop app if needed:

```powershell
python scripts\desktop_app.py
```

Use **Add Folder** to approve a local folder for DocVault. Then click **Start Agent**. DocVault watches only approved folders and scans existing supported files when the agent starts.

The desktop app shows OCR readiness, approved folders, processed documents, review items, selected document details, and actions such as open, approve, print, export, and reprocess.

You can still start the watcher, worker, and API without the desktop window:

```powershell
python main.py
```

Default API: `http://127.0.0.1:8000`

Authenticated requests can use either header:

```text
X-API-Token: change-me-local-token
Authorization: Bearer change-me-local-token
```

## Acceptance Flow

In the desktop app, approve a folder before placing files there for automatic monitoring. DocVault does not monitor `data\inbox`; files in that internal inbox are processed only when explicitly requested through the inbox-processing or import workflow.

For approved local folders, processed files are moved into a category subfolder of the folder they came from. Low-confidence files remain in `data\review\<category>` until approved; approving or correcting a review item moves and renames the on-disk file into a category subfolder of its original local folder.

Approved folders may be watched recursively and must not overlap. Multi-file imports support immediate local processing or saving files in the inbox for later processing. Expiry reminders are stored locally and can be completed or dismissed.

Supported extensions: `.pdf`, `.jpg`, `.jpeg`, `.png`, `.tif`, `.tiff`, `.docx`, `.html`, `.htm`, `.txt`.

DocVault waits for a stable file, hashes it, skips duplicates, queues a job, preprocesses, OCRs/extracts text, classifies, extracts fields, validates, decides GREEN/YELLOW/RED, generates tags/name/folder, moves the file safely, writes audit records, and refreshes FTS search. Exact duplicate detection is based on file content, not filename; a local folder scan also checks already queued or processing hashes so same-content files with different names in one scan are not both imported. Size evidence contributes directly to classification scores when reliable DPI is available. WIA scans retain scanner-reported horizontal/vertical DPI in image metadata and return pixel dimensions in the scan response.

The desktop **Scan** action opens the Windows WIA device selector and acquires one page at 300 DPI. An optional site label is stored as a searchable `location:<label>` tag. Physical scanning requires an installed WIA-compatible scanner and is available on Windows only.

See [Claim traceability](docs/CLAIM_TRACEABILITY.md) for the current claim-to-module-to-test mapping and the limits verified by automated tests.
See [Architecture](docs/ARCHITECTURE.md) for the current Flutter/API/local-processing/Drive/WIA component diagram.

Useful API calls:

```powershell
curl.exe -H "X-API-Token: change-me-local-token" http://127.0.0.1:8000/api/status
curl.exe -H "X-API-Token: change-me-local-token" "http://127.0.0.1:8000/api/search?q=passport"
curl.exe -H "X-API-Token: change-me-local-token" http://127.0.0.1:8000/api/review
```

Health is intentionally simple:

```powershell
curl.exe http://127.0.0.1:8000/api/health
```

## Scanner Simulation

```powershell
python scripts\simulate_scan.py
```

The simulator creates a synthetic A4 scan in `data\samples` and runs size measurement. To scan with a physical WIA device, open the desktop app and choose **Scan**, or call the authenticated `POST /api/scanner/scan` endpoint with `{"dpi":300,"location":"Main office"}`. Automated tests mock the WIA COM bridge; they do not prove compatibility with a specific scanner or driver.

## Tests

After installing dependencies:

```powershell
pytest -q
python scripts\evaluate_synthetic.py
```

The tests cover hashing, classifier, correction learning, extractor, validators, decision engine, naming, size measurement, search, API authentication, previews, dry-run, PDF merging, DPAPI protection, email intake/TLS, digest idempotency, mocked Drive write-back, WIA command construction, authenticated print-copy stamping, source-format extraction, and processing. They use synthetic inputs and do not start the folder watcher or exercise physical scanner hardware.

To evaluate against an actual labeled dataset, prepare a local UTF-8 CSV with required `expected,text` columns and optional `id,size_class` columns, then run:

```powershell
python scripts\evaluate_dataset.py .\path\to\labeled-documents.csv --output .\evaluation.json
```

The report compares rules-only, rules-plus-size, and all-features classification, including the error rate among GREEN auto-filed predictions. The evaluator reads the dataset locally; do not commit personal documents or OCR text to the repository. No representative real-world labeled dataset is included, so the bundled evaluation remains synthetic until the patent holders supply an approved test set.

## Privacy, email, and Drive

The default local database, managed documents, Google OAuth data, and email credentials are protected with Windows DPAPI for the current Windows user. On startup, existing managed document files are migrated to the protected format; legacy settings and OAuth files are migrated when read. Moving the encrypted database/files to another Windows account or losing the Windows user profile makes them unrecoverable; there is no recovery key or key escrow. Files outside DocVault-managed storage remain under their existing filesystem protection. Preview, print, upload, and export operations may create temporary or user-requested plaintext copies; download/ZIP/PDF exports are intentionally readable outputs. The OS manages swap/pagefile behavior, and power loss can leave temporary files until cleanup.

Configure SMTP and optional IMAP under **Settings → Email delivery and intake**. SMTP requires STARTTLS or implicit TLS on port 465. IMAP checks unread mail periodically and accepts supported PDF, image, DOCX, HTML, and TXT attachments within configured processing limits. Automatic email rules are created explicitly by the user; each matching processed/approved document is queued for delivery. The runtime must remain running for polling, outgoing-rule delivery, OS reminder notifications, and the weekly digest.

Google Drive write-back is off by default for every approved source. Enabling it requests full Drive file access and permits DocVault to rename and move supported items into category folders; reconnect Drive to grant the expanded OAuth scope. Import-only remains the default.

The dry-run control is available on an approved watched folder and previews at most 50 files by default (100 maximum); it does not create document records, move or rename source files, or execute automatic email actions. PDF merge accepts PDF and image documents (2–50 inputs, up to 200 MiB and 500 output pages); DOCX/HTML/TXT conversion is not included.

Corrections add terms from the corrected document's OCR to local learning data. Terms influence classification only after they appear in at least two distinct corrected documents of the same category. This is a conservative keyword signal, not model training or an accuracy guarantee. Aadhaar values detected in OCR fields, search snippets, and review text are masked; a detected Aadhaar-bearing document's whole preview is hidden until explicit reveal, which also reveals its source preview and writes an audit event. Detection still depends on OCR quality.

Windows DPAPI, Windows notification delivery, Google OAuth/Drive write-back, and email services have regression or mocked coverage but still require acceptance with the intended Windows account, scanner/driver, OAuth project, and mail provider. The real-data evaluator is ready, but real-set validation remains pending because no privacy-approved labeled dataset has been supplied.

## Phone Upload

The Windows desktop app can watch approved Windows folders. A phone browser cannot safely grant a Python Windows process continuous access to phone folders. For phone demos, connect the phone to the same network and upload selected files to:

```text
POST /api/documents/upload
```

The uploaded file enters the same OCR, classification, search, and database pipeline. The desktop app first calls `POST /api/documents/classify` to prepare a no-save recommendation; the final upload accepts `filename`, `document_type`, `human_confirmed=true`, and an absolute `destination_path` chosen by the user. Confirmed uploads cannot target `data\organized`. Uploads without human confirmation continue to follow the confidence-based review flow.

## Important Safety Notes

DocVault never deletes original documents automatically and never overwrites existing destinations. Every move writes `audit_log`. Revert uses audit history instead of guessing paths.

Documents stay local. The optional document assistant retrieves matching OCR excerpts and cites source documents; it does not generate or infer facts.
