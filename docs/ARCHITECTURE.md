# DocVault architecture

```mermaid
flowchart LR
    UI["Flutter Windows desktop"] -->|Authenticated local REST API| API["FastAPI"]
    API --> WIA["Windows WIA scanner"]
    WIA --> INTAKE["Scan image + actual DPI"]
    INTAKE --> PIPE["Document processing pipeline"]
    WATCH["Approved local folders"] --> QUEUE["Watcher + job queue"]
    QUEUE --> PIPE
    DRIVE["Google Drive import + opt-in write-back"] -->|Download supported files| PIPE
    API -->|Process, upload, or scan requests| PIPE
    API -->|Deferred inbox imports| STORE
    PIPE --> PRE["Preprocess: PDF, images, DOCX, HTML, TXT"]
    PRE --> OCR["Local OCR / direct text extraction"]
    OCR --> CLASSIFY["Fields + rules + measured-size scoring"]
    CLASSIFY --> DECISION{"Confidence decision"}
    DECISION -->|High confidence| ROUTE["Rename, tag, route"]
    DECISION -->|Review needed| REVIEW["Review and correction"]
    REVIEW --> ROUTE
    ROUTE --> STORE["Local document files"]
    STORE -->|Windows DPAPI at rest| PROTECTED["Encrypted managed files"]
    ROUTE --> DB["SQLite metadata + tags + audit"]
    DB -->|Serialized DB protected by current-user DPAPI| PROTECTED_DB["Encrypted database"]
    DB --> FTS["SQLite FTS search"]
    API --> FTS
    API --> DB
    API --> PRINT["PDF/image print copy with ID + source SHA-256 mark"]
    PRINT -->|Windows default printer| PRINTER["Selected printer"]
    MAIL["IMAP intake / TLS SMTP"] -->|Attachments + explicit rules| PIPE
    NOTIFY["Running agent scheduler"] -->|Reminders + weekly digest| OS["Windows notification / optional email"]
    CORRECTION["User correction"] -->|Repeated terms across distinct documents| CLASSIFY
    DRYRUN["Approved-folder dry run"] -->|Read-only classification preview| CLASSIFY
```

The scanner communicates with a WIA-compatible device on Windows. Google Drive write-back is off by default and requires explicit per-source opt-in after OAuth consent. OCR, classification, metadata, and file organization run locally. DPAPI binds protected data to the current Windows user; there is no recovery key. Temporary plaintext copies may exist during preview, print, and user-requested exports.
