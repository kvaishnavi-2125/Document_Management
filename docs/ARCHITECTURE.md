# DocVault architecture

```mermaid
flowchart LR
    UI["Flutter Windows desktop app"] -->|Authenticated local REST API| API["FastAPI API"]
    EXT["Chrome Web Clipper"] -->|User-triggered page text upload to loopback| API
    TRAY["Windows tray app / status UI"] -->|Status, reminders, actions| API
    API --> WIA["Windows WIA scanner"]
    WIA --> INTAKE["Scan image + actual DPI"]
    INTAKE --> PIPE["Document processing pipeline"]
    WATCH["Approved local folders"] --> QUEUE["Watcher + job queue"]
    QUEUE --> PIPE
    DRIVE["Approved Google Drive folder"] -->|Poll every 2 min; encrypted working copy| PIPE
    API -->|Process, upload, or scan requests| PIPE
    API -->|Deferred inbox imports| STORE
    PIPE --> PRE["Preprocess: PDF, images, DOCX, HTML, TXT"]
    PRE --> OCR["Local OCR / direct text extraction"]
    OCR --> CLASSIFY["Fields + rules + measured-size scoring"]
    CLASSIFY --> DECISION{"Confidence decision"}
    DECISION -->|High confidence| ROUTE["Rename, tag, route"]
    DECISION -->|Review needed| REVIEW["Review, correction, keyword learning"]
    REVIEW --> ROUTE
    ROUTE --> STORE["Local managed/working file"]
    STORE -->|Auto-organize enabled + Drive move succeeds: delete local copy| DRIVE
    STORE -->|Windows DPAPI at rest| PROTECTED["Encrypted managed files"]
    ROUTE --> DB["SQLite metadata + tags + audit"]
    DB -->|Serialized DB protected by current-user DPAPI| PROTECTED_DB["Encrypted database"]
    DB --> FTS["SQLite FTS search"]
    API --> FTS
    API --> DB
    API --> PRINT["Print copy with document ID + source SHA-256 mark"]
    PRINT -->|Windows default printer| PRINTER["Selected printer"]
    MAIL["IMAP intake + TLS SMTP"] -->|Attachments + explicit rules| PIPE
    NOTIFY["Running agent scheduler"] -->|Reminders + weekly digest + tray status| OS["Windows notifications / tray"]
    CORRECTION["User correction"] -->|Repeated terms across distinct corrected documents| CLASSIFY
    DRYRUN["Approved-folder dry run"] -->|Read-only classification preview| CLASSIFY
```

The Chrome Manifest V3 Web Clipper is an optional user-triggered client: it captures readable text, title, and URL from the active page and uploads them as a text document to the loopback API. It does not scrape in the background or contact remote services, and it is separate from the Google Drive connector. Approved Drive folders are polled every two minutes. When auto-organization is explicitly enabled, supported files are processed from encrypted local working copies, moved/renamed in Drive after successful classification or review, and the local document copy is then removed. OCR text, fields, tags, and audit/index metadata remain in the DPAPI-encrypted local database. The Flutter Windows desktop app and Windows tray/status companion provide the other client surfaces. The scanner communicates with a WIA-compatible device on Windows. DPAPI binds protected data to the current Windows user; there is no recovery key. Temporary plaintext copies may exist during processing, preview, print, and user-requested exports.
