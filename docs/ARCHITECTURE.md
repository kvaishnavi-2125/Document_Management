# DocVault architecture

```mermaid
flowchart LR
    UI["Flutter Windows desktop app (local files/folders only)"] -->|Authenticated local REST API; local-only document queries| API["FastAPI API"]
    EXT["Chrome extension (Drive organizer, email setup)"] -->|User-triggered actions to loopback| API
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

The Chrome Manifest V3 extension is the only client for Google Drive and email connection settings. Drive files are read-only unless the user explicitly enables auto-organization. The Flutter Windows desktop app is limited to local files and approved local folders; its document, review, search, assistant, and export requests exclude Drive-linked records and Drive working copies while processing is in progress. Approved Drive folders are polled every two minutes; unchanged processed files are skipped, while new or changed files are processed. When auto-organization is explicitly enabled, supported files are processed from encrypted local working copies, moved/renamed in Drive after successful classification or review, and the local document copy is then removed. OCR text, fields, tags, and audit/index metadata remain in the DPAPI-encrypted local database. The Windows tray/status companion provides the other local client surface. The scanner communicates with a WIA-compatible device on Windows. DPAPI binds protected data to the current Windows user; there is no recovery key. Temporary plaintext copies may exist during processing, preview, print, and user-requested exports.
