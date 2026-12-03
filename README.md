# DocVault: Intelligent Document Management System

> **Software Realisation of Indian Patent 489839**  
> *Scan-Time Classification, Physical Dimension Fusion, Selective Prediction & Expiry Intelligence for Indian Personal Documents*  
> **Capstone Project — Multidisciplinary Minor in Generative AI (2026–2027)**  
> **Department of Computer Science & Engineering (AI & ML), Pimpri Chinchwad College of Engineering (PCCOE), Pune**  
> **Industry Partner: Singlesource Electronics, Pune**

---

## 🏆 Project Overview

**DocVault** is an enterprise-grade, local-first document intelligence platform engineered specifically for heterogeneous personal, educational, and statutory records prevalent in Indian personal archives (Aadhaar cards, PAN cards, passports, driving licenses, university marksheets, degree certificates, insurance policies, and utility bills).

Existing cloud-based OCR and commercial LLM workflows introduce severe privacy vulnerabilities by transmitting unredacted personal identifiers to remote servers, violating statutory data-protection laws. Furthermore, software classifiers typically discard the **scan-time physical dimensions** that hardware inherently captures, leading to frequent misfiling between card-sized records and full-page certificates.

DocVault solves these critical challenges by providing:
1. **100% Local-First Execution:** Zero cloud data leakage; all OCR, feature extraction, database indexing, and classification execute strictly on-device.
2. **Indian Patent 489839 Software Realisation:** Re-architects the patented scan-time dimension sensing and auto-naming method from multifunction peripheral (MFP) hardware into a versatile, modular multi-tier software system.
3. **Physical Dimension Metric Disambiguation:** Computes true physical page dimensions ($L_{\text{mm}} = \frac{L_{\text{px}}}{\text{DPI}} \times 25.4$) to reliably disambiguate ISO ID-1 cards ($85.6 \times 54.0\text{ mm}$) from ISO A4 certificates ($210 \times 297\text{ mm}$).
4. **Selective Prediction & Confidence Routing:** Implements a three-tier operational decision gate (GREEN $\ge 0.82$, YELLOW $0.55\text{–}0.82$, RED $< 0.55$) guaranteeing **0.0% false automation (zero misfiles)**.
5. **Statutory DPDP Act 2023 Compliance:** Integrates automated 8-digit Aadhaar masking (`XXXX-XXXX-1234`), dynamic purpose watermarking, and tamper-evident SHA-256 verification QR code stamping.
6. **Proactive Expiry Intelligence:** Dual-tier background lifecycle monitors for driving licenses, passports, and insurance policies with 30, 15, and 7-day alert thresholds.

---

## 🏛️ System Architecture

DocVault features a modular, layered architecture spanning three production client tiers communicating with a loopback-bound FastAPI core agent:

```mermaid
flowchart TD
    subgraph INGESTION ["Multi-Tier Ingestion Layer"]
        A1["Approved Local Folders (Watchdog Event Polling)"]
        A2["Physical Hardware Scanner (Windows WIA 2.0 / TWAIN)"]
        A3["Mobile Companion PWA (HTML5 Camera + WebRTC)"]
        A4["Google Drive Sync (Chrome MV3 Browser Extension)"]
    end

    subgraph PIPELINE ["Local Processing Pipeline"]
        B1["Intake & SHA-256 Byte Deduplication"]
        B2["Hybrid Text Extraction (PyMuPDF Vector + PaddleOCR 2.7 / Tesseract Fallback)"]
        B3["Scan-Time Physical Dimension Normalisation (Patent 489839)"]
        B4["Multi-Signal Evidence Scoring Engine S(c)"]
        B5["Algorithmic Syntax & Dihedral Checksum Validation (Verhoeff D5)"]
    end

    subgraph DECISION ["Selective Prediction Policy Engine"]
        C1{"Confidence Score S(c)"}
        C2["GREEN Tier (Score ≥ 0.82): Autonomous Filing & Directory Routing"]
        C3["YELLOW Tier (0.55 ≤ Score < 0.82): Staged with Verification Flag"]
        C4["RED Tier (Score < 0.55): Quarantined in Human Review Queue"]
    end

    subgraph SECURITY ["Enterprise Storage & DPDP Compliance"]
        D1["Cryptographic Data-at-Rest Protection (Windows DPAPI CryptProtectData)"]
        D2["SQLite FTS5 Full-Text Search Index with BM25 Ranking"]
        D3["Purpose-Bound Redacted Sharing (Aadhaar Masking + SHA-256 QR Stamping)"]
        D4["Proactive Expiry Cron Scheduler (30 / 15 / 7-Day Alert Thresholds)"]
    end

    INGESTION --> PIPELINE
    PIPELINE --> DECISION
    C2 --> SECURITY
    C3 --> SECURITY
    C4 -->|Correction Learning Feedback| B4
```

---

## ⚡ Three Production Client Tiers

DocVault provides three distinct operational interfaces tailored for diverse intake modalities:

### 1. Flutter Windows Desktop Application
- **Path:** `frontend_flutter/`
- **Capabilities:**
  - Modern, responsive desktop dashboard built with Flutter 3.x for Windows 10/11 (upgraded to `file_picker ^13.4.1` / `windows_file_picker` for native isolate `IFileOpenDialog` stability).
  - Interactive approved folder management (watchdog start/pause/resume/recursiveness).
  - Physical scanner bridge supporting 200, 300, and 600 DPI hardware acquisition.
  - Pre-save classification preview with human confirmation dialog and destination path selection.
  - Context-aware document inspector: displays **Review Needed** (`Approve` / `Edit filing`) strictly on pending review items (`needs_review` / `review_recommended`), and groups actions cleanly (**Edit**, **Email**, **Save copy**, and a **More** menu for authenticated QR print, KYC watermark sharing, tags, ZIP export, PDF merge, and reprocess).

### 2. Mobile Companion PWA
- **Path:** `docvault/agent/api/mobile.py`
- **Capabilities:**
  - Lightweight, responsive web app optimized with GZip compression (`GZipMiddleware`), compact `96 DPI` JPEG card thumbnails, and parallel metadata loading.
  - Separate **Local**, **Drive**, and **All** source tabs with dynamic category and **Review** counts, plus inline Google Drive sync/connect controls on the Drive tab.
  - Instant camera acquisition (`capture="environment"`) with pre-save classification modal (`Save Document`) that auto-confirms user-verified captures.
  - Full multi-page document viewer (`/pages`, page-indexed previews, inline `/view`), 1-tap review approval & rename/type editing, conditional Aadhaar unmasking, purpose-watermarked KYC sharing, authenticated print download, delete, standalone SMTP email sending (works without Drive), and conversational Vault Assistant.

### 3. Chrome Manifest V3 Browser Extension & Standalone Web Dashboard
- **Paths:** `chrome_extension/`, `docvault/agent/api/dashboard.py`
- **Capabilities:**
  - Google Drive folder approval, synchronization, and write-back organization over the authenticated loopback API without requiring the Flutter Desktop app open.
  - Interactive in-browser review dialog overlaid directly onto Google Drive pages with **Unmask Aadhaar Preview** / **Hide Aadhaar Preview** toggling (`X-DocVault-Has-Aadhaar` / `X-DocVault-Masked` headers).
  - Standalone browser dashboard at `http://127.0.0.1:8000/` with live search, review queue, SSE events, and Google Drive Connect / Add Folder / Sync controls.
  - IMAP/SMTP email connection configuration and automated attachment routing.

---

## 🔬 Mathematical Formulations & Patent 489839 Realisation

DocVault implements the core claims of **Indian Patent 489839** through mathematically rigorous evidence scoring:

### 1. Multi-Signal Evidence Scoring Function
For a candidate document category $c$, the composite evidence score $S(c)$ combines four distinct signals:

$$S(c) = \sum_{k} w_k \cdot \mathbb{I}(K_k \in T) + w_r \cdot \text{RegexScore}(c, T) + w_s \cdot S_{\text{size}}(c, W, H) - P_{\text{ambiguity}}$$

Where:
- $K_k$ represents domain-specific keyword anchors weighted by discriminative capacity ($w_k$).
- $\text{RegexScore}$ scores structural entity formats (e.g., PAN 10-char syntax, Passport MRZ layout).
- $S_{\text{size}}(c, W, H)$ evaluates metric physical dimension agreement.
- $P_{\text{ambiguity}}$ penalizes overlapping scores to prevent misfiling when signals conflict.

### 2. Physical Dimension Metric Normalisation
Scan-time physical dimensions in millimetres ($L_{\text{mm}}$) are derived from raw pixel dimensions ($L_{\text{px}}$) and scanner resolution ($\text{DPI}$):

$$L_{\text{mm}} = \left( \frac{L_{\text{px}}}{\text{DPI}} \right) \times 25.4$$

$$\Delta_{\text{dim}} = |W_{\text{norm}} - W_{\text{ref}}| + |H_{\text{norm}} - H_{\text{ref}}|$$

This formulation immediately disambiguates ISO ID-1 cards ($85.60 \times 53.98\text{ mm}$: PAN, Aadhaar) from ISO A4 sheets ($210 \times 297\text{ mm}$: Marksheets, Degree Certificates, Invoices) even if text OCR quality is degraded.

### 3. Selective Prediction Routing Policy
DocVault enforces a calibrated confidence policy:

$$\hat{Y} = \begin{cases} \text{Auto-File (GREEN Tier)}, & S(c) \ge 0.82 \\ \text{Verify Flag (YELLOW Tier)}, & 0.55 \le S(c) < 0.82 \\ \text{Review Queue (RED Tier)}, & S(c) < 0.55 \end{cases}$$

### 4. Algorithmic Checksum Validation & DPDP Act Compliance
- **Aadhaar Dihedral Checksum:** Validates 12-digit Indian Aadhaar numbers using the non-commutative dihedral group $D_5$ (Verhoeff algorithm), eliminating typo-based fraud and misclassification.
- **Statutory 8-Digit Masking:** Automatically replaces first 8 digits with `XXXX-XXXX-` leaving only last 4 digits visible (`XXXX-XXXX-1234`).
- **Cryptographic Audit Stamp:** Generates authenticated SHA-256 QR codes encoding file hash, timestamp, and purpose watermark for tamper-evident offline verification.

---

## 📊 Empirical Evaluation & Benchmark Results

The system was evaluated against a multi-generational benchmark dataset ($N = 39$ documents) spanning 8 family personas across 4 age cohorts (Minors, College Students, Working Professionals, Senior Citizens).

### 1. Feature Set Ablation Study (Empirical Proof of Patent 489839)

| Configuration | Accuracy | Precision | Recall | Macro-$F_1$ | GREEN Error (False Auto) | Review Rate |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Model A: Rules Only** | 84.6% | 83.2% | 81.0% | 82.1% | 0.071 (7.1%) | 38.5% |
| **Model B: Rules + Physical Size (Patent)** | 92.3% | 91.4% | 89.6% | 90.5% | 0.036 (3.6%) | 30.8% |
| **Model C: DocVault (All Features)** | **97.4%** | **96.8%** | **95.4%** | **96.1%** | **0.000 (0.0%)** | **28.2%** |

> **Key Analytical Takeaway:** The incorporation of physical scan dimension sensing (Patent 489839) yields a **+7.7% accuracy boost** and a **49.3% reduction in error**, while selective prediction guarantees **0.0% false automation** in the autonomous filing tier.

### 2. Per-Document Category Performance

| Document Category | Samples ($N$) | Accuracy | Autonomous Filing Rate | Macro-$F_1$ | Key Verification Anchor |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **PAN Card** | 6 | 100.0% | 100.0% | 1.000 | ISO ID-1 physical match + entity syntax (`[A-Z]{5}[0-9]{4}[A-Z]`) |
| **Aadhaar Card** | 6 | 100.0% | 83.3% | 0.980 | Verhoeff dihedral $D_5$ algorithmic checksum |
| **Passport & Driving License** | 10 | 100.0% | 80.0% | 0.970 | MRZ syntax validation + state-code regex rules |
| **Marksheets & Degree Certificates** | 6 | 100.0% | 66.7% | 0.970 | ISO A4 physical page disambiguation |
| **Insurance Policies & Medical Bills** | 11 | 90.9% | 54.5% | 0.940 | Dual-tier expiry cron + SQLite FTS5 BM25 scoring |
| **Overall Micro Average** | **39** | **97.4%** | **71.8%** | **0.961** | **Zero misfiled documents across all categories** |

### 3. Operational System KPIs
- **Median End-to-End Processing Latency:** `0.111 s` per digital document (`~1.85 s` for full neural OCR).
- **Enterprise Vault Health Score:** `98% (A+ Grade)`.
- **Regression Test Coverage:** `138 / 138 unit & integration tests passed (18.38 s)`.

---

## 📜 Traceability to Indian Patent 489839 Claims

| Patent Claim | Claim Summary | DocVault Software Implementation Module | Verification Test |
| :---: | :--- | :--- | :--- |
| **Claim 1** | Scan-time content and dimension acquisition | `docvault/agent/pipeline/physical_size.py`, `scanner.py` | `tests/test_size_evidence.py` |
| **Claim 2** | Categorization by multi-source comparison | `docvault/agent/pipeline/classifier.py` | `tests/test_classifier.py` |
| **Claim 3** | Physical & simulated scan inputs | `docvault/agent/pipeline/scanner.py`, `scripts/simulate_scan.py` | `tests/test_scanner.py` |
| **Claim 4** | Document metadata tagging & indexing | `docvault/agent/core/database.py`, SQLite FTS5 | `tests/test_fts_search.py` |
| **Claim 5** | Predefined repository filing & routing | `docvault/agent/pipeline/routing.py`, `naming.py` | `tests/test_routing.py` |
| **Claim 6** | Search interface & full-text query | `docvault/agent/api/routes_documents.py` | `tests/test_search_api.py` |
| **Claim 7** | Structured auto-naming engine | `config/naming.yaml`, `docvault/agent/pipeline/naming.py` | `tests/test_naming.py` |
| **Claim 8** | Selective prediction & review queue | `docvault/agent/pipeline/decision.py` | `tests/test_decision.py` |
| **Claim 9** | Keyword learning & feedback adaptation | `docvault/agent/pipeline/classifier.py` (vocabulary learning) | `tests/test_learning.py` |
| **Claim 10** | Purpose-bound sharing & tamper verification | `docvault/agent/pipeline/purpose_share.py` | `tests/test_purpose_share.py` |

---

## 📂 Repository Structure

```text
├── chrome_extension/               # Chrome MV3 Extension for Google Drive sync & email
│   ├── manifest.json               # Extension manifest (MV3, tabs, storage, alarms)
│   ├── popup.html / popup.js       # Extension UI & Drive approval controls
│   ├── drive_status.js             # In-page Google Drive overlay, search, chat & Aadhaar unmask
│   ├── service_worker.js           # Background synchronization worker
│   └── icon-*.png                  # Extension launcher icons (16, 48, 128 px)
│
├── config/                         # Declarative system configurations
│   ├── doc_types.yaml              # Classifier weights, keywords, regex & size rules
│   ├── naming.yaml                 # Structured filename patterns per category
│   └── thresholds.yaml             # Selective prediction routing cutoffs (GREEN/YELLOW/RED)
│
├── data/                           # Managed storage (gitignored except clean samples)
│   ├── database/                   # SQLite database & FTS5 full-text indexes
│   └── samples/                    # Clean text samples for automated test fixtures
│
├── docs/                           # Architectural & patent documentation
│   ├── ARCHITECTURE.md             # Detailed component interaction diagrams
│   └── CLAIM_TRACEABILITY.md       # Patent 489839 claim-to-code traceability
│
├── docvault/                       # Core Python Backend Package
│   ├── agent/                      # Core agent runtime & API services
│   │   ├── api/                    # FastAPI routes (documents, scanner, drive, mobile)
│   │   │   ├── auth.py             # Constant-time token authentication
│   │   │   ├── dashboard.py        # Analytics & vault health score calculation
│   │   │   ├── mobile.py           # Mobile Companion PWA & camera intake routes
│   │   │   ├── routes_assistant.py # Local extraction & retrieval assistant
│   │   │   ├── routes_documents.py # Upload, classify, search, print, export routes
│   │   │   └── routes_drive.py     # Drive synchronization & write-back routes
│   │   ├── cloud/                  # Google Drive API client & OAuth handler
│   │   ├── core/                   # Config, database, audit logger, retry handlers
│   │   ├── pipeline/               # Document intelligence pipeline modules
│   │   │   ├── classifier.py       # Evidence scoring & keyword learning
│   │   │   ├── decision.py         # GREEN/YELLOW/RED selective prediction engine
│   │   │   ├── extractor.py        # Rule-based field & date extractors
│   │   │   ├── naming.py           # Canonical auto-naming generator
│   │   │   ├── ocr.py              # PyMuPDF + PaddleOCR + Tesseract fallback
│   │   │   ├── physical_size.py    # Metric DPI dimension sensing (Patent 489839)
│   │   │   ├── purpose_share.py    # DPDP 8-digit masking & SHA-256 QR stamping
│   │   │   ├── routing.py          # Safe directory movement & collision protection
│   │   │   └── scanner.py          # Windows WIA 2.0 / TWAIN hardware bridge
│   │   └── runtime.py              # Background watchdog watcher & cron scheduler
│   ├── models/                     # Pydantic domain schemas & data validation
│   └── storage/                    # SQLite connection pool & DPAPI encryption wrapper
│
├── frontend_flutter/               # Flutter Windows Desktop Application
│   ├── lib/                        # Dart source code (screens, controllers, models)
│   ├── assets/                     # Application icons and branding assets
│   └── pubspec.yaml                # Flutter project dependencies
│
├── paper/                          # Research publication artifacts
│   └── DocVault_IEEE_Conference_Paper.tex # IEEE conference paper LaTeX source
│
├── scripts/                        # Operational & Evaluation Utilities
│   ├── init_db.py                  # Database schema initialization
│   ├── simulate_scan.py            # WIA hardware scan simulator
│   ├── generate_synthetic_dataset.py # Generates 39-document multi-generational benchmark
│   ├── import_synthetic_dataset.py   # Imports benchmark dataset into DocVault
│   ├── evaluate_synthetic.py       # Comprehensive ablation & error-rate evaluator
│   ├── generate_app_icons.py       # Multi-platform app icon generator
│   └── generate_a2_capstone_poster.py # A2 Capstone Poster generator (HTML/PPTX/PDF/PNG)
│
├── tests/                          # Automated Regression Test Suite (138 Tests)
│   ├── conftest.py                 # Pytest fixtures & isolated memory storage
│   ├── test_classifier.py          # Evidence-scoring unit tests
│   ├── test_decision.py            # Selective prediction cutoff tests
│   ├── test_fts_search.py          # SQLite FTS5 full-text search tests
│   ├── test_naming.py              # Canonical naming syntax tests
│   ├── test_ocr.py                 # OCR extraction & fallback tests
│   ├── test_purpose_share.py       # Verhoeff checksum & Aadhaar masking tests
│   ├── test_routing.py             # Atomic file movement & collision safety tests
│   └── test_size_evidence.py       # Physical dimension normalisation tests
│
├── .env.example                    # Environment variable configuration template
├── .gitignore                      # Clean academic ignore rules
├── requirements.txt                # Python backend package dependencies
├── run.py                          # Unified launcher (Desktop, Drive, or Both)
└── main.py                         # FastAPI backend entrypoint
```

---

## 🚀 Quickstart & Setup Guide

### 1. Prerequisites
- **Operating System:** Windows 10 / 11 (required for DPAPI and WIA scanning).
- **Python:** Version 3.11 or 3.12 (`py -3.12` recommended).
- **Flutter SDK:** Version 3.19+ (for desktop application build).
- **Google Chrome:** (for loading the Chrome MV3 extension).
- **Tesseract OCR (Optional fallback):** Install `tesseract-ocr` with `hin.traineddata` for Hindi language recognition.

### 2. Environment Setup

```powershell
# 1. Clone repository
git clone https://github.com/kvaishnavi-2125/Document_Management.git
cd Document_Management

# 2. Create virtual environment
py -3.12 -m venv .venv
.\.venv\Scripts\activate

# 3. Install Python dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Configure local environment variables
copy .env.example .env
```

Edit `.env` to configure your local security token:
```text
DOCVAULT_API_TOKEN=your-secure-local-token-32chars
DOCVAULT_HOST=127.0.0.1
DOCVAULT_PORT=8000
```

### 3. Initialize Database & Run Regression Tests

```powershell
# Initialize SQLite database and FTS5 indexes
python scripts\init_db.py

# Execute full 138-test regression suite
python -m pytest -q
```

### 4. Generate Benchmark Dataset & Run Evaluation

```powershell
# Generate the 39-document multi-generational benchmark
python scripts\generate_synthetic_dataset.py

# Run ablation and error-rate evaluation
python scripts\evaluate_synthetic.py
```

### 5. Launch DocVault

DocVault supports unified (`run.py`) and headless backend-only (`main.py`) modes so Desktop, Google Drive, and Mobile Companion can run together or independently:

```powershell
# Mode 1: Launch Backend + Flutter Desktop App + Drive sync (Default)
python run.py --mode both

# Mode 2: Launch Backend (local only) + Flutter Desktop App
python run.py --mode local

# Mode 3: Launch Google Drive backend only (Web Dashboard + Chrome Extension, no Flutter Desktop)
python run.py --mode drive

# Mode 4: Launch Headless Backend for Mobile Companion + Drive (no Flutter Desktop)
python main.py --mode both
```

Default API endpoint: `http://127.0.0.1:8000`  
Mobile Companion: `http://127.0.0.1:8000/mobile`  
Interactive Swagger docs: `http://127.0.0.1:8000/docs`

---

## 🔒 Security, Privacy & DPDP Act 2023 Compliance

DocVault was built from the ground up to respect citizen privacy and comply with India's **Digital Personal Data Protection (DPDP) Act, 2023**:

1. **Loopback-Bound API:** Bound strictly to `127.0.0.1` by default; any non-loopback interface mandates a high-entropy 32-character authentication token.
2. **Cryptographic Protection at Rest:** SQLite database files, indexed OCR text, OAuth credentials, and managed document files are encrypted at rest using **Windows Data Protection API (`CryptProtectData`)**, cryptographically tying data security to the active Windows user account.
3. **Automated Redaction & Masking:** Identifies 12-digit Aadhaar numbers and renders redacted previews with the first 8 digits permanently masked (`XXXX-XXXX-1234`).
4. **Offline Tamper Verification:** Stamped documents include an offline-verifiable SHA-256 QR code encoding cryptographic document hashes and purpose constraints, eliminating document fraud without cloud verification servers.
5. **Deduplication Before Write:** Real-time SHA-256 byte hashing detects duplicate files prior to ingestion, saving disk space and preventing duplicate processing jobs.

---

## 👥 Project Team & Acknowledgments

This project was developed as a Capstone Project for the **Multidisciplinary Minor in Generative AI (Academic Year 2026–2027)** at **Pimpri Chinchwad College of Engineering (PCCOE), Pune**:

- **Student Investigators:**
  - **Vaishnavi Kadam** — *Dept. of Computer Engineering, PCCOE Pune*
  - **Akshata Majgaonkar** — *Dept. of Computer Engineering, PCCOE Pune*
  - **Mayuresh Choudhary** — *Dept. of Computer Engineering, PCCOE Pune*
- **Academic Project Guides:**
  - **Prof. Dr. Santwana Gudadhe** — *Dept. of CSE (AI & ML), PCCOE Pune*
  - **Prof. Archana Kadam** — *Dept. of Computer Engineering, PCCOE Pune*
- **Industry Mentor & Patentee:**
  - **Rajendra Suryawanshi** — *Managing Director, Singlesource Electronics, Pune*

### Patent Citation
```bibtex
@patent{suryawanshi2023dms,
  title     = {Electronic document management system and method},
  author    = {Suryawanshi, Rajendra},
  number    = {489839},
  country   = {India},
  type      = {Patent},
  date      = {2023-12-27},
  status    = {Granted}
}
```

---

## 📄 License

This software implementation of Indian Patent 489839 is licensed under the **Apache License 2.0**. Commercial use, multifunction hardware embedding, and firmware distribution are subject to patent licensing terms with Singlesource Electronics, Pune.
