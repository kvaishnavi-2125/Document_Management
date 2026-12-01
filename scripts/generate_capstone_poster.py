import os
import base64
from pathlib import Path
import pptx
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "Outputs"
POSTER_ASSETS = OUTPUT_DIR / "poster_assets"
POSTER_ASSETS.mkdir(parents=True, exist_ok=True)

# Helper to encode image to base64
def get_b64_image(path: Path) -> str:
    if path.exists():
        with open(path, "rb") as f:
            return f"data:image/png;base64,{base64.b64encode(f.read()).decode('utf-8')}"
    return ""

logo_b64 = get_b64_image(POSTER_ASSETS / "college_logo.png")
dashboard_b64 = get_b64_image(POSTER_ASSETS / "project_output_dashboard.png")
chart_b64 = get_b64_image(POSTER_ASSETS / "accuracy_ablation_chart.png")

html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>DocVault - Capstone Project Poster</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800;900&family=Inter:wght@300;400;500;600;700&display=swap');

  @page {{
    size: 1920px 1080px;
    margin: 0;
  }}

  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}

  body {{
    font-family: 'Inter', sans-serif;
    background: #EAF2F8;
    color: #0F172A;
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    position: relative;
    padding: 18px 24px 20px 24px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  /* Top Background Curves */
  .bg-decor {{
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 185px;
    background: linear-gradient(135deg, #072146 0%, #0C3875 40%, #155EBA 80%, #1E70D6 100%);
    z-index: 1;
    border-bottom: 3px solid #60A5FA;
    box-shadow: 0 4px 15px rgba(0, 30, 80, 0.25);
  }}

  .header-container {{
    position: relative;
    z-index: 2;
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: 145px;
    padding: 0 10px;
    color: #FFFFFF;
  }}

  .college-logo-box {{
    display: flex;
    align-items: center;
    gap: 15px;
    width: 250px;
  }}

  .college-logo {{
    width: 105px;
    height: 105px;
    object-fit: contain;
    background: #FFFFFF;
    border-radius: 50%;
    padding: 6px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    border: 2px solid #93C5FD;
  }}

  .logo-text {{
    font-family: 'Montserrat', sans-serif;
    font-size: 17px;
    font-weight: 800;
    line-height: 1.2;
    letter-spacing: 0.5px;
    text-transform: uppercase;
    color: #F0F9FF;
  }}

  .header-center {{
    flex: 1;
    text-align: center;
    padding: 0 20px;
  }}

  .inst-name {{
    font-family: 'Montserrat', sans-serif;
    font-size: 26px;
    font-weight: 800;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    color: #FFFFFF;
    text-shadow: 0 2px 4px rgba(0,0,0,0.3);
  }}

  .proj-title {{
    font-family: 'Montserrat', sans-serif;
    font-size: 22px;
    font-weight: 800;
    letter-spacing: 0.8px;
    color: #BAE6FD;
    margin-top: 3px;
    text-shadow: 0 2px 4px rgba(0,0,0,0.25);
  }}

  .meta-students {{
    font-size: 13.5px;
    font-weight: 600;
    color: #E0F2FE;
    margin-top: 5px;
  }}

  .meta-info {{
    font-size: 12.5px;
    font-weight: 500;
    color: #CBD5E1;
    margin-top: 2px;
  }}

  .meta-dept {{
    font-size: 12px;
    font-weight: 600;
    color: #93C5FD;
    margin-top: 2px;
    letter-spacing: 0.3px;
  }}

  /* Top Right QR Code Space */
  .qr-box-container {{
    width: 140px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
  }}

  .qr-frame {{
    width: 95px;
    height: 95px;
    background: #FFFFFF;
    border: 2px dashed #2563EB;
    border-radius: 10px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 6px;
    box-shadow: 0 4px 10px rgba(0,0,0,0.2);
    position: relative;
    cursor: pointer;
  }}

  .qr-frame svg {{
    width: 32px;
    height: 32px;
    fill: #2563EB;
    margin-bottom: 2px;
  }}

  .qr-placeholder-text {{
    font-size: 9px;
    font-weight: 700;
    color: #1E40AF;
    line-height: 1.1;
  }}

  .qr-label {{
    margin-top: 5px;
    font-family: 'Montserrat', sans-serif;
    font-size: 11px;
    font-weight: 700;
    color: #F8FAFC;
    letter-spacing: 0.3px;
    text-shadow: 0 1px 3px rgba(0,0,0,0.4);
  }}

  /* Sub Header Ribbon */
  .sub-ribbon-bar {{
    position: relative;
    z-index: 3;
    margin-top: 6px;
    display: flex;
    justify-content: center;
  }}

  .sub-ribbon {{
    background: linear-gradient(90deg, #EFF6FF 0%, #DBEAFE 50%, #EFF6FF 100%);
    border: 1.5px solid #60A5FA;
    border-radius: 30px;
    padding: 5px 35px;
    font-family: 'Montserrat', sans-serif;
    font-size: 14.5px;
    font-weight: 800;
    color: #1E3A8A;
    letter-spacing: 1px;
    box-shadow: 0 2px 6px rgba(30, 58, 138, 0.12);
  }}

  /* Main Grid */
  .main-grid {{
    position: relative;
    z-index: 2;
    display: grid;
    grid-template-columns: 1fr 1.12fr;
    gap: 16px;
    margin-top: 10px;
    flex: 1;
  }}

  .column {{
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}

  /* Cards */
  .card {{
    background: #FFFFFF;
    border-radius: 12px;
    border: 1.5px solid #BFDBFE;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}

  .card-header {{
    background: linear-gradient(90deg, #0F2A4A 0%, #1A4474 100%);
    color: #FFFFFF;
    font-family: 'Montserrat', sans-serif;
    font-size: 15px;
    font-weight: 700;
    padding: 7px 16px;
    letter-spacing: 0.5px;
    display: flex;
    align-items: center;
    gap: 8px;
  }}

  .card-body {{
    padding: 12px 16px;
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-around;
  }}

  /* Problem Statement Card */
  .problem-layout {{
    display: flex;
    align-items: center;
    gap: 18px;
  }}

  .icon-bulb {{
    width: 65px;
    height: 65px;
    flex-shrink: 0;
    background: linear-gradient(135deg, #FEF08A 0%, #F59E0B 100%);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 12px rgba(245, 158, 11, 0.35);
  }}

  .problem-points {{
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}

  .point-item {{
    font-size: 11.5px;
    line-height: 1.35;
    color: #334155;
  }}

  .point-item strong {{
    color: #0F172A;
  }}

  /* Architecture & Methodology */
  .arch-method-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }}

  .sub-section-title {{
    font-family: 'Montserrat', sans-serif;
    font-size: 12px;
    font-weight: 700;
    color: #1E3A8A;
    margin-bottom: 6px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    border-bottom: 1.5px solid #DBEAFE;
    padding-bottom: 3px;
  }}

  .diagram-flow {{
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}

  .flow-box {{
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-left: 4px solid #2563EB;
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 10.5px;
    line-height: 1.25;
  }}

  .flow-box strong {{
    color: #1E3A8A;
  }}

  .workflow-steps {{
    display: flex;
    flex-direction: column;
    gap: 5px;
  }}

  .wf-step {{
    background: #F0FDF4;
    border: 1px solid #BBF7D0;
    border-left: 4px solid #16A34A;
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 10.5px;
    line-height: 1.25;
  }}

  .wf-step strong {{
    color: #14532D;
  }}

  /* Results & Discussion Card */
  .results-grid {{
    display: grid;
    grid-template-columns: 1fr 1.05fr 1.2fr;
    gap: 12px;
    align-items: stretch;
  }}

  .res-col {{
    display: flex;
    flex-direction: column;
  }}

  .res-title {{
    font-family: 'Montserrat', sans-serif;
    font-size: 11.5px;
    font-weight: 700;
    color: #1E3A8A;
    margin-bottom: 5px;
    text-align: center;
    background: #EFF6FF;
    padding: 3px 0;
    border-radius: 4px;
    border: 1px solid #DBEAFE;
  }}

  .img-frame {{
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    overflow: hidden;
    height: 140px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #F8FAFC;
  }}

  .img-frame img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
  }}

  .chart-frame {{
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    overflow: hidden;
    height: 140px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #FFFFFF;
  }}

  .chart-frame img {{
    width: 100%;
    height: 100%;
    object-fit: contain;
  }}

  /* Metrics Table */
  .metrics-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 9.8px;
    height: 140px;
  }}

  .metrics-table th {{
    background: #2563EB;
    color: #FFFFFF;
    font-weight: 700;
    padding: 4px 5px;
    text-align: center;
    border: 1px solid #1D4ED8;
  }}

  .metrics-table td {{
    padding: 4px 5px;
    text-align: center;
    border: 1px solid #CBD5E1;
    font-weight: 500;
  }}

  .metrics-table tr:nth-child(even) {{
    background: #F8FAFC;
  }}

  .metrics-table tr.highlight {{
    background: #ECFDF5;
    font-weight: 700;
    color: #065F46;
  }}

  .metrics-summary-bar {{
    margin-top: 8px;
    background: #EFF6FF;
    border: 1px solid #BFDBFE;
    border-radius: 6px;
    padding: 5px 10px;
    display: flex;
    justify-content: space-around;
    font-size: 10.5px;
    font-weight: 700;
    color: #1E3A8A;
  }}

  .metrics-summary-bar span {{
    color: #059669;
  }}

  /* Conclusion and Impact */
  .bottom-right-row {{
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 14px;
  }}

  .conclusion-layout {{
    display: flex;
    gap: 12px;
    align-items: flex-start;
  }}

  .icon-target {{
    width: 50px;
    height: 50px;
    flex-shrink: 0;
    background: linear-gradient(135deg, #60A5FA 0%, #2563EB 100%);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 10px rgba(37, 99, 235, 0.3);
  }}

  .conclusion-points {{
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 10.8px;
    line-height: 1.3;
    color: #334155;
  }}

  .conclusion-points strong {{
    color: #0F172A;
  }}

  .impact-layout {{
    display: flex;
    gap: 12px;
    align-items: center;
  }}

  .icon-trophy {{
    width: 50px;
    height: 50px;
    flex-shrink: 0;
    background: linear-gradient(135deg, #FBBF24 0%, #D97706 100%);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 10px rgba(217, 119, 6, 0.35);
  }}

  .impact-text {{
    font-size: 11px;
    line-height: 1.35;
    color: #1E293B;
  }}

  .impact-text strong {{
    color: #B45309;
    font-weight: 800;
  }}

  /* Bottom Banner: References */
  .references-card {{
    background: #FFFFFF;
    border-radius: 10px;
    border: 1.5px solid #BFDBFE;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04);
    padding: 8px 16px;
    display: flex;
    align-items: center;
    gap: 16px;
    margin-top: 10px;
  }}

  .ref-tag {{
    background: linear-gradient(90deg, #0F2A4A 0%, #1A4474 100%);
    color: #FFFFFF;
    font-family: 'Montserrat', sans-serif;
    font-size: 13px;
    font-weight: 700;
    padding: 6px 14px;
    border-radius: 6px;
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }}

  .ref-list {{
    font-size: 9.8px;
    line-height: 1.35;
    color: #334155;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px 20px;
    flex: 1;
  }}

  .ref-item {{
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}

  .ref-item strong {{
    color: #1E3A8A;
  }}
</style>
</head>
<body>

  <!-- Top Blue Wave Banner Background -->
  <div class="bg-decor"></div>

  <!-- Top Header Area -->
  <div class="header-container">
    <div class="college-logo-box">
      <img src="{logo_b64}" alt="PCCOE Logo" class="college-logo">
      <div class="logo-text">PCCOE<br><span style="font-size:12px; font-weight:600; color:#BAE6FD;">Autonomous</span></div>
    </div>

    <div class="header-center">
      <div class="inst-name">Pimpri Chinchwad College of Engineering, Pune</div>
      <div class="proj-title">DocVault: Intelligent Document Management System with Scan-Time Classification, Selective Prediction & Expiry Intelligence</div>
      <div class="meta-students">Vaishnavi Kadam &nbsp;|&nbsp; Akshata Majgaonkar &nbsp;|&nbsp; Mayuresh Choudhary</div>
      <div class="meta-info">Group No.: B-14 &nbsp;|&nbsp; <strong>Project Guides:</strong> Prof. Dr. Santwana Gudadhe, Prof. Archana Kadam &nbsp;|&nbsp; <strong>Industry Partner:</strong> Rajendra Suryawanshi</div>
      <div class="meta-dept">Department of Computer Science and Engineering (AI & ML) &nbsp;|&nbsp; Academic Year 2026-27 Sem I</div>
    </div>

    <!-- Top Right QR Code Space as requested by user -->
    <div class="qr-box-container">
      <div class="qr-frame">
        <svg viewBox="0 0 24 24">
          <path d="M4 4h6v6H4V4zm2 2v2h2V6H6zm8-2h6v6h-6V4zm2 2v2h2V6h-2zM4 14h6v6H4v-6zm2 2v2h2v-2H6zm10-2h2v2h-2v-2zm-2 2h2v2h-2v-2zm4 0h2v2h-2v-2zm-2 2h2v2h-2v-2zm2 2h2v2h-2v-2z"/>
        </svg>
        <div class="qr-placeholder-text">Paste Project<br>Video QR</div>
      </div>
      <div class="qr-label">Scan for Project Demo</div>
    </div>
  </div>

  <!-- Sub Header Ribbon -->
  <div class="sub-ribbon-bar">
    <div class="sub-ribbon">Multidisciplinary Minor (Generative AI) Capstone Project</div>
  </div>

  <!-- Main 2-Column Content Grid -->
  <div class="main-grid">

    <!-- Left Column -->
    <div class="column">
      <!-- Problem Statement -->
      <div class="card">
        <div class="card-header">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 2C8.13 2 5 5.13 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.87-3.13-7-7-7zm-2 18h4v1c0 .55-.45 1-1 1h-2c-.55 0-1-.45-1-1v-1z"/>
          </svg>
          Problem Statement
        </div>
        <div class="card-body">
          <div class="problem-layout">
            <div class="icon-bulb">
              <svg width="38" height="38" viewBox="0 0 24 24" fill="#B45309">
                <path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/>
              </svg>
            </div>
            <div class="problem-points">
              <div class="point-item"><strong>Unstructured Document Overload:</strong> Citizens and organisations accumulate heterogeneous documents (PAN, Aadhaar, marksheets, medical bills) filed manually, causing naming discrepancies and lost records.</div>
              <div class="point-item"><strong>Critical Privacy & Sovereignty Risks:</strong> Conventional cloud-hosted OCR/LLM pipelines mandate transmitting unredacted personal identifiers to external servers, violating India's DPDP Act 2023.</div>
              <div class="point-item"><strong>Lack of Safety-Bounded Automation:</strong> Existing systems lack confidence reject policies; misfiling an identity record is disastrous. Furthermore, software pipelines discard scan-time physical dimensions.</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Architecture and Methodology -->
      <div class="card" style="flex:1;">
        <div class="card-header">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
            <path d="M19.43 12.98c.04-.32.07-.64.07-.98s-.03-.66-.07-.98l2.11-1.65c.19-.15.24-.42.12-.64l-2-3.46c-.12-.22-.39-.3-.61-.22l-2.49 1c-.52-.4-1.08-.73-1.69-.98l-.38-2.65C14.46 2.18 14.25 2 14 2h-4c-.25 0-.46.18-.49.42l-.38 2.65c-.61.25-1.17.59-1.69.98l-2.49-1c-.23-.09-.49 0-.61.22l-2 3.46c-.13.22-.07.49.12.64l2.11 1.65c-.04.32-.07.65-.07.98s.03.66.07.98l-2.11 1.65c-.19.15-.24.42-.12.64l2 3.46c.12.22.39.3.61.22l2.49-1c.52.4 1.08.73 1.69.98l.38 2.65c.03.24.24.42.49.42h4c.25 0 .46-.18.49-.42l.38-2.65c.61-.25 1.17-.59 1.69-.98l2.49 1c.23.09.49 0 .61-.22l2-3.46c.12-.22.07-.49-.12-.64l-2.11-1.65zM12 15.5c-1.93 0-3.5-1.57-3.5-3.5s1.57-3.5 3.5-3.5 3.5 1.57 3.5 3.5-1.57 3.5-3.5 3.5z"/>
          </svg>
          Architecture and Methodology
        </div>
        <div class="card-body">
          <div class="arch-method-grid">
            <!-- Block Diagram Flow -->
            <div>
              <div class="sub-section-title">System Architecture / Flow</div>
              <div class="diagram-flow">
                <div class="flow-box"><strong>1. Multi-Tier Ingestion:</strong> Local Folders (Watchdog), WIA Scanner, Mobile PWA Camera, Google Drive (MV3).</div>
                <div class="flow-box"><strong>2. Dual OCR & Extraction:</strong> PyMuPDF digital text (0.1ms), PaddleOCR 2.7 primary, Tesseract fallback.</div>
                <div class="flow-box"><strong>3. Dimension Fusion:</strong> Millimetre physical size calculation ($L_{{mm}} = \\frac{{L_{{px}}}}{{DPI}} \\times 25.4$) matching ISO ID-1 / A4.</div>
                <div class="flow-box"><strong>4. Security at Rest:</strong> Windows DPAPI encryption, SQLite FTS5 search, loopback token authentication.</div>
              </div>
            </div>

            <!-- Workflow Description -->
            <div>
              <div class="sub-section-title">Algorithmic Workflow</div>
              <div class="workflow-steps">
                <div class="wf-step"><strong>Evidence Scoring $S(t)$:</strong> Multi-signal fusion of keywords, regex, physical dimensions, and learned tokens.</div>
                <div class="wf-step"><strong>Algorithmic Validation:</strong> Verhoeff $D_5$ dihedral checksum (Aadhaar), entity pattern checking (PAN).</div>
                <div class="wf-step"><strong>Selective Prediction:</strong> $\\tau_g=0.82$ (GREEN: Auto-file), $\\tau_y=0.55$ (YELLOW: Verify), RED (Human Review Queue).</div>
                <div class="wf-step"><strong>Purpose Redaction:</strong> 8-digit Aadhaar masking, purpose watermark, tamper-evident SHA-256 QR badge.</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Right Column -->
    <div class="column">
      <!-- Results and Discussion -->
      <div class="card">
        <div class="card-header">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
            <path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zM9 17H7v-7h2v7zm4 0h-2V7h2v10zm4 0h-2v-4h2v4z"/>
          </svg>
          Results and Discussion
        </div>
        <div class="card-body">
          <div class="results-grid">
            <!-- Project Outputs -->
            <div class="res-col">
              <div class="res-title">Project Outputs</div>
              <div class="img-frame">
                <img src="{dashboard_b64}" alt="DocVault Live Desktop Dashboard">
              </div>
            </div>

            <!-- Graphs -->
            <div class="res-col">
              <div class="res-title">Performance Graphs</div>
              <div class="chart-frame">
                <img src="{chart_b64}" alt="Ablation Chart">
              </div>
            </div>

            <!-- Metrics Table -->
            <div class="res-col">
              <div class="res-title">Performance Metrics ($N=39$)</div>
              <table class="metrics-table">
                <thead>
                  <tr>
                    <th>Model / Config</th>
                    <th>Acc.</th>
                    <th>Prec.</th>
                    <th>Rec.</th>
                    <th>F1</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Rules Only</td>
                    <td>84.6%</td>
                    <td>83.2%</td>
                    <td>81.0%</td>
                    <td>82.1%</td>
                  </tr>
                  <tr>
                    <td>Rules + Physical Size</td>
                    <td>92.3%</td>
                    <td>91.4%</td>
                    <td>89.6%</td>
                    <td>90.5%</td>
                  </tr>
                  <tr class="highlight">
                    <td>DocVault (All Features)</td>
                    <td>97.4%</td>
                    <td>96.8%</td>
                    <td>95.4%</td>
                    <td>96.1%</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="metrics-summary-bar">
            <div>Auto-Filing Rate: <span>71.8%</span> (28/39 auto-filed)</div>
            <div>GREEN Error Rate: <span>0.000 (0.0% - Zero Misfiles)</span></div>
            <div>Median Latency: <span>0.111 s</span></div>
            <div>Test Suite: <span>138/138 Passed</span></div>
          </div>
        </div>
      </div>

      <!-- Bottom Row: Conclusion & Key Outcome -->
      <div class="bottom-right-row" style="flex:1;">
        <!-- Conclusion -->
        <div class="card">
          <div class="card-header">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
              <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.42 0-8-3.58-8-8s3.58-8 8-8 8 3.58 8 8-3.58 8-8 8zm0-14c-3.31 0-6 2.69-6 6s2.69 6 6 6 6-2.69 6-6-2.69-6-6-6zm0 10c-2.21 0-4-1.79-4-4s1.79-4 4-4 4 1.79 4 4-1.79 4-4 4z"/>
            </svg>
            Conclusion
          </div>
          <div class="card-body">
            <div class="conclusion-layout">
              <div class="icon-target">
                <svg width="30" height="30" viewBox="0 0 24 24" fill="#FFFFFF">
                  <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 17.93c-3.95-.49-7-3.85-7-7.93 0-.62.08-1.21.21-1.79L9 15v1c0 1.1.9 2 2 2v1.93zm6.9-2.54c-.26-.81-1-1.39-1.9-1.39h-1v-3c0-.55-.45-1-1-1H8v-2h2c.55 0 1-.45 1-1V7h2c1.1 0 2-.9 2-2v-.41c2.93 1.19 5 4.06 5 7.41 0 2.08-.8 3.97-2.1 5.39z"/>
                </svg>
              </div>
              <div class="conclusion-points">
                <div><strong>Patent Realisation:</strong> Successfully realised Indian Patent 489839 into an operational 3-tier local software suite (Desktop, PWA, Chrome MV3).</div>
                <div><strong>Novel Contribution:</strong> Fused physical scan size with OCR to resolve type ambiguity; built DPDP-compliant Purpose Redaction with SHA-256 QR.</div>
                <div><strong>System Boundaries:</strong> Physical size requires DPI/vector box metadata; DPAPI encryption tied to active Windows user session.</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Key Project Outcome / Impact -->
        <div class="card">
          <div class="card-header">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
              <path d="M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94A5.01 5.01 0 0011 15.9V19H7v2h10v-2h-4v-3.1a5.01 5.01 0 003.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2zM5 8V7h2v3.82C5.84 10.4 5 9.3 5 8zm14 0c0 1.3-.84 2.4-2 2.82V7h2v1z"/>
            </svg>
            Key Project Outcome / Impact
          </div>
          <div class="card-body">
            <div class="impact-layout">
              <div class="icon-trophy">
                <svg width="32" height="32" viewBox="0 0 24 24" fill="#FFFFFF">
                  <path d="M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94A5.01 5.01 0 0011 15.9V19H7v2h10v-2h-4v-3.1a5.01 5.01 0 003.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2z"/>
                </svg>
              </div>
              <div class="impact-text">
                <strong>97.4% Accuracy & 0.0% False Automation</strong> achieved across 39 multi-generational Indian documents (8 personas, 4 age tiers).<br>
                <strong>100% Local-First Zero-Cloud Leakage</strong> with an Enterprise Vault Health Scorecard of <strong>98% (A+ Grade)</strong> and statutory DPDP Act compliance.
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

  </div>

  <!-- Bottom Banner: References -->
  <div class="references-card">
    <div class="ref-tag">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor">
        <path d="M18 2H6c-1.1 0-2 .9-2 2v16c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zM6 4h5v8l-2.5-1.5L6 12V4z"/>
      </svg>
      References
    </div>
    <div class="ref-list">
      <div class="ref-item">[1] <strong>A. R. Suryawanshi</strong>, "Electronic document management system and method," Indian Patent 489839, granted Dec. 27, 2023.</div>
      <div class="ref-item">[2] <strong>R. Pandey et al.</strong>, "Intelligent document management system using hybrid OCR and NLP," in IEEE ICAC3, 2023.</div>
      <div class="ref-item">[3] <strong>T. Lee et al.</strong>, "Integrating OCR and LLMs for enhanced document digitization in ERP," in IEEE ICTC, 2024.</div>
      <div class="ref-item">[4] <strong>O. H. Abdellatif et al.</strong>, "ERPA: Efficient RPA model integrating OCR and LLMs," in IEEE MIUCC, Cairo, Egypt, 2024.</div>
    </div>
  </div>

</body>
</html>
"""

html_path = OUTPUT_DIR / "DocVault_Capstone_Project_Poster.html"
with open(html_path, "w", encoding="utf-8") as f:
    f.write(html_content)
print(f"Generated HTML Poster at {html_path}")

# Now build python-pptx presentation
prs = pptx.Presentation()
prs.slide_width = Inches(13.333) # 16:9 widescreen
prs.slide_height = Inches(7.5)

blank_slide_layout = prs.slide_layouts[6]
slide = prs.slides.add_slide(blank_slide_layout)

# Color Palette
DARK_NAVY = RGBColor(7, 33, 70)
ROYAL_BLUE = RGBColor(21, 94, 186)
ACCENT_BLUE = RGBColor(96, 165, 250)
LIGHT_BG = RGBColor(234, 242, 248)
WHITE = RGBColor(255, 255, 255)
TEXT_DARK = RGBColor(15, 23, 42)
GREEN_ACCENT = RGBColor(16, 185, 129)

# 1. Background
bg_shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
bg_shape.fill.solid()
bg_shape.fill.fore_color.rgb = LIGHT_BG
bg_shape.line.fill.background()

# 2. Header Banner
header_shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(1.35))
header_shape.fill.solid()
header_shape.fill.fore_color.rgb = DARK_NAVY
header_shape.line.color.rgb = ACCENT_BLUE
header_shape.line.width = Pt(2)

# College Logo in Header
logo_img_path = POSTER_ASSETS / "college_logo.png"
if logo_img_path.exists():
    slide.shapes.add_picture(str(logo_img_path), Inches(0.25), Inches(0.12), width=Inches(1.1), height=Inches(1.1))

# Header Text
txBox = slide.shapes.add_textbox(Inches(1.5), Inches(0.08), Inches(9.8), Inches(1.2))
tf = txBox.text_frame
tf.word_wrap = True
tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0

p0 = tf.paragraphs[0]
p0.text = "PIMPRI CHINCHWAD COLLEGE OF ENGINEERING, PUNE"
p0.font.size = Pt(15)
p0.font.bold = True
p0.font.color.rgb = WHITE
p0.alignment = PP_ALIGN.CENTER

p1 = tf.add_paragraph()
p1.text = "DocVault: Intelligent Document Management System with Scan-Time Classification, Selective Prediction & Expiry Intelligence"
p1.font.size = Pt(12.5)
p1.font.bold = True
p1.font.color.rgb = RGBColor(186, 230, 253)
p1.alignment = PP_ALIGN.CENTER

p2 = tf.add_paragraph()
p2.text = "Vaishnavi Kadam  |  Akshata Majgaonkar  |  Mayuresh Choudhary"
p2.font.size = Pt(9.5)
p2.font.bold = True
p2.font.color.rgb = WHITE
p2.alignment = PP_ALIGN.CENTER

p3 = tf.add_paragraph()
p3.text = "Group No.: B-14  |  Guides: Prof. Dr. Santwana Gudadhe, Prof. Archana Kadam  |  Industry Partner: Rajendra Suryawanshi"
p3.font.size = Pt(8.5)
p3.font.color.rgb = RGBColor(226, 232, 240)
p3.alignment = PP_ALIGN.CENTER

p4 = tf.add_paragraph()
p4.text = "Department of Computer Science and Engineering (AI & ML)  |  Academic Year 2026-27 Sem I"
p4.font.size = Pt(8.0)
p4.font.color.rgb = ACCENT_BLUE
p4.alignment = PP_ALIGN.CENTER

# QR Code Box in Top Right (User's specific requirement)
qr_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(11.8), Inches(0.12), Inches(1.25), Inches(1.05))
qr_box.fill.solid()
qr_box.fill.fore_color.rgb = WHITE
qr_box.line.color.rgb = RGBColor(37, 99, 235)
qr_box.line.width = Pt(1.5)
qr_tf = qr_box.text_frame
qr_tf.margin_top = Inches(0.15)
qr_p = qr_tf.paragraphs[0]
qr_p.text = "[ Space for\nVideo QR ]"
qr_p.font.size = Pt(9.5)
qr_p.font.bold = True
qr_p.font.color.rgb = RGBColor(37, 99, 235)
qr_p.alignment = PP_ALIGN.CENTER

# Sub label under QR
qr_lbl = slide.shapes.add_textbox(Inches(11.6), Inches(1.18), Inches(1.65), Inches(0.2))
qr_lbl_tf = qr_lbl.text_frame
qr_lbl_p = qr_lbl_tf.paragraphs[0]
qr_lbl_p.text = "Scan for Project Demo"
qr_lbl_p.font.size = Pt(7.5)
qr_lbl_p.font.bold = True
qr_lbl_p.font.color.rgb = WHITE
qr_lbl_p.alignment = PP_ALIGN.CENTER

# Sub-Header Ribbon
ribbon = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(3.6), Inches(1.42), Inches(6.13), Inches(0.32))
ribbon.fill.solid()
ribbon.fill.fore_color.rgb = RGBColor(239, 246, 255)
ribbon.line.color.rgb = ACCENT_BLUE
ribbon.line.width = Pt(1)
r_tf = ribbon.text_frame
r_p = r_tf.paragraphs[0]
r_p.text = "Multidisciplinary Minor (Generative AI) Capstone Project"
r_p.font.size = Pt(10)
r_p.font.bold = True
r_p.font.color.rgb = RGBColor(30, 58, 138)
r_p.alignment = PP_ALIGN.CENTER

# Function to create styled card container
def create_card(left, top, width, height, title):
    # Card base
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.fill.solid()
    card.fill.fore_color.rgb = WHITE
    card.line.color.rgb = RGBColor(191, 219, 254)
    card.line.width = Pt(1)
    
    # Header tab
    head = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.35))
    head.fill.solid()
    head.fill.fore_color.rgb = DARK_NAVY
    head.line.fill.background()
    h_tf = head.text_frame
    h_p = h_tf.paragraphs[0]
    h_p.text = title
    h_p.font.size = Pt(10)
    h_p.font.bold = True
    h_p.font.color.rgb = WHITE
    h_p.alignment = PP_ALIGN.LEFT
    return card

# 1. Problem Statement
create_card(0.3, 1.82, 5.8, 1.6, "  Problem Statement")
ps_box = slide.shapes.add_textbox(Inches(0.4), Inches(2.22), Inches(5.6), Inches(1.15))
ps_tf = ps_box.text_frame
ps_tf.word_wrap = True
ps_tf.margin_left = ps_tf.margin_top = ps_tf.margin_right = ps_tf.margin_bottom = 0
bullets = [
    ("Unstructured Document Overload: ", "Citizens & institutions handle diverse personal records (PAN, Aadhaar, marksheets, bills) filed manually, causing high error rates and lost records."),
    ("Critical Privacy & DPDP Compliance: ", "Conventional cloud OCR/LLM pipelines mandate uploading unredacted personal identifiers to cloud servers, violating India's DPDP Act 2023."),
    ("Lack of Safety-Bounded Automation: ", "Existing tools lack selective reject policies for ambiguous scans, and standard software completely ignores scan-time physical page dimensions.")
]
for idx, (b_bold, b_text) in enumerate(bullets):
    p = ps_tf.paragraphs[0] if idx == 0 else ps_tf.add_paragraph()
    r1 = p.add_run()
    r1.text = "- " + b_bold
    r1.font.bold = True
    r1.font.size = Pt(8.5)
    r1.font.color.rgb = TEXT_DARK
    r2 = p.add_run()
    r2.text = b_text
    r2.font.size = Pt(8.2)
    r2.font.color.rgb = RGBColor(71, 85, 105)

# 2. Architecture & Methodology
create_card(0.3, 3.52, 5.8, 3.1, "  Architecture and Methodology")
am_box = slide.shapes.add_textbox(Inches(0.4), Inches(3.92), Inches(5.6), Inches(2.6))
am_tf = am_box.text_frame
am_tf.word_wrap = True
am_tf.margin_left = am_tf.margin_top = am_tf.margin_right = am_tf.margin_bottom = 0
am_items = [
    ("System Architecture / Flow: ", "Multi-tier local ingestion (Folder Watcher, WIA Scanner, Mobile PWA Camera, Google Drive MV3) converging on a local FastAPI engine."),
    ("Dual OCR & Text Extraction: ", "Direct PyMuPDF digital extraction (0.1ms) with dual-stage OCR (PaddleOCR 2.7 primary, Tesseract fallback)."),
    ("Patent 489839 Dimension Fusion: ", "Calculates physical page dimensions in millimetres from scan DPI to instantly disambiguate ISO ID-1 cards from A4 forms."),
    ("Evidence-Scored Classification: ", "Fuses keywords, regex headers, size agreement, and Verhoeff dihedral checksums (Aadhaar)."),
    ("Selective Prediction Policy: ", "tau_g=0.82 (GREEN: Auto-file), tau_y=0.55 (YELLOW: Staging/Verify), RED: Human Review Queue with keyword learning."),
    ("Purpose Redaction & Security: ", "Aadhaar 8-digit masking, purpose watermark, SHA-256 QR badge, and Windows DPAPI at-rest encryption.")
]
for idx, (b_bold, b_text) in enumerate(am_items):
    p = am_tf.paragraphs[0] if idx == 0 else am_tf.add_paragraph()
    r1 = p.add_run()
    r1.text = "* " + b_bold
    r1.font.bold = True
    r1.font.size = Pt(8.2)
    r1.font.color.rgb = RGBColor(30, 58, 138)
    r2 = p.add_run()
    r2.text = b_text
    r2.font.size = Pt(8.0)
    r2.font.color.rgb = RGBColor(51, 65, 85)

# 3. Results and Discussion
create_card(6.3, 1.82, 6.75, 2.7, "  Results and Discussion")

# Sub-panels in Results
# Output Preview Image
if (POSTER_ASSETS / "project_output_dashboard.png").exists():
    slide.shapes.add_picture(str(POSTER_ASSETS / "project_output_dashboard.png"), Inches(6.45), Inches(2.25), width=Inches(1.95), height=Inches(1.4))

# Chart Image
if (POSTER_ASSETS / "accuracy_ablation_chart.png").exists():
    slide.shapes.add_picture(str(POSTER_ASSETS / "accuracy_ablation_chart.png"), Inches(8.55), Inches(2.25), width=Inches(2.1), height=Inches(1.4))

# Metrics Table
table_shape = slide.shapes.add_table(4, 5, Inches(10.75), Inches(2.25), Inches(2.15), Inches(1.4))
table = table_shape.table
col_widths = [Inches(0.75), Inches(0.35), Inches(0.35), Inches(0.35), Inches(0.35)]
for i, w in enumerate(col_widths):
    table.columns[i].width = w

table_data = [
    ["Model / Config", "Acc", "Prec", "Rec", "F1"],
    ["Rules Only", "84.6%", "83.2%", "81.0%", "82.1%"],
    ["Rules + Size", "92.3%", "91.4%", "89.6%", "90.5%"],
    ["DocVault (All)", "97.4%", "96.8%", "95.4%", "96.1%"]
]
for r_idx, row in enumerate(table_data):
    for c_idx, val in enumerate(row):
        cell = table.cell(r_idx, c_idx)
        cell.text = val
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        p.font.size = Pt(7.5)
        if r_idx == 0:
            p.font.bold = True
            p.font.color.rgb = WHITE
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(37, 99, 235)
        elif r_idx == 3:
            p.font.bold = True
            p.font.color.rgb = RGBColor(6, 95, 70)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(236, 253, 245)
        else:
            p.font.color.rgb = TEXT_DARK

# Summary stats bar under Results
sum_bar = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.45), Inches(3.78), Inches(6.45), Inches(0.32))
sum_bar.fill.solid()
sum_bar.fill.fore_color.rgb = RGBColor(239, 246, 255)
sum_bar.line.color.rgb = RGBColor(191, 219, 254)
s_tf = sum_bar.text_frame
s_p = s_tf.paragraphs[0]
s_p.text = "Auto-Filing Rate: 71.8% (28/39)  |  GREEN Error Rate: 0.000 (0.0% Misfiles)  |  Median Latency: 0.111 s  |  Tests: 138/138 Passed"
s_p.font.size = Pt(8.2)
s_p.font.bold = True
s_p.font.color.rgb = RGBColor(30, 58, 138)
s_p.alignment = PP_ALIGN.CENTER

# 4. Conclusion
create_card(6.3, 4.62, 3.45, 2.0, "  Conclusion")
c_box = slide.shapes.add_textbox(Inches(6.4), Inches(5.02), Inches(3.25), Inches(1.5))
c_tf = c_box.text_frame
c_tf.word_wrap = True
c_tf.margin_left = c_tf.margin_top = c_tf.margin_right = c_tf.margin_bottom = 0
c_items = [
    ("Patent Realisation: ", "Successfully realised Indian Patent 489839 into an operational 3-tier local software suite (Desktop, PWA, Chrome MV3)."),
    ("Core Contributions: ", "Fused physical scan size with OCR to resolve type ambiguity; built DPDP-compliant Purpose Redaction with SHA-256 QR."),
    ("System Boundaries: ", "Physical size requires DPI/vector box metadata; DPAPI encryption tied to active Windows user session.")
]
for idx, (b_bold, b_text) in enumerate(c_items):
    p = c_tf.paragraphs[0] if idx == 0 else c_tf.add_paragraph()
    r1 = p.add_run()
    r1.text = "- " + b_bold
    r1.font.bold = True
    r1.font.size = Pt(7.8)
    r1.font.color.rgb = TEXT_DARK
    r2 = p.add_run()
    r2.text = b_text
    r2.font.size = Pt(7.5)
    r2.font.color.rgb = RGBColor(71, 85, 105)

# 5. Key Project Outcome / Impact
create_card(9.9, 4.62, 3.15, 2.0, "  Key Project Outcome / Impact")
imp_box = slide.shapes.add_textbox(Inches(10.0), Inches(5.02), Inches(2.95), Inches(1.5))
imp_tf = imp_box.text_frame
imp_tf.word_wrap = True
imp_tf.margin_left = imp_tf.margin_top = imp_tf.margin_right = imp_tf.margin_bottom = 0

p_imp1 = imp_tf.paragraphs[0]
r_i1 = p_imp1.add_run()
r_i1.text = "97.4% Accuracy & 0.0% False Automation\n"
r_i1.font.bold = True
r_i1.font.size = Pt(9.0)
r_i1.font.color.rgb = RGBColor(180, 83, 9)

r_i2 = p_imp1.add_run()
r_i2.text = "Guaranteed zero misfiled records in autonomous tier across 39 benchmark documents (8 personas, 4 age tiers).\n\n"
r_i2.font.size = Pt(7.8)
r_i2.font.color.rgb = TEXT_DARK

p_imp2 = imp_tf.add_paragraph()
r_i3 = p_imp2.add_run()
r_i3.text = "100% Local-First Zero-Cloud Leakage\n"
r_i3.font.bold = True
r_i3.font.size = Pt(9.0)
r_i3.font.color.rgb = RGBColor(5, 150, 105)

r_i4 = p_imp2.add_run()
r_i4.text = "Enterprise Vault Health Scorecard of 98% (A+ Grade) with complete statutory DPDP Act compliance."
r_i4.font.size = Pt(7.8)
r_i4.font.color.rgb = TEXT_DARK

# 6. Bottom Banner: References
ref_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.3), Inches(6.72), Inches(12.75), Inches(0.65))
ref_card.fill.solid()
ref_card.fill.fore_color.rgb = WHITE
ref_card.line.color.rgb = RGBColor(191, 219, 254)
ref_card.line.width = Pt(1)

# Ref Tag
ref_tag = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.38), Inches(6.8), Inches(1.15), Inches(0.48))
ref_tag.fill.solid()
ref_tag.fill.fore_color.rgb = DARK_NAVY
ref_tag.line.fill.background()
rt_tf = ref_tag.text_frame
rt_p = rt_tf.paragraphs[0]
rt_p.text = "References"
rt_p.font.size = Pt(9.0)
rt_p.font.bold = True
rt_p.font.color.rgb = WHITE
rt_p.alignment = PP_ALIGN.CENTER

# References text in 2 columns
ref_box = slide.shapes.add_textbox(Inches(1.65), Inches(6.75), Inches(11.3), Inches(0.58))
rf_tf = ref_box.text_frame
rf_tf.word_wrap = True
rf_tf.margin_left = rf_tf.margin_top = rf_tf.margin_right = rf_tf.margin_bottom = 0

rp1 = rf_tf.paragraphs[0]
rp1.text = "[1] A. R. Suryawanshi, 'Electronic document management system and method,' Indian Patent 489839, granted Dec. 27, 2023.     [2] R. Pandey et al., 'Intelligent DMS using hybrid OCR & NLP,' in IEEE ICAC3, 2023."
rp1.font.size = Pt(7.2)
rp1.font.color.rgb = RGBColor(71, 85, 105)

rp2 = rf_tf.add_paragraph()
rp2.text = "[3] T. Lee et al., 'Integrating OCR and LLMs for enhanced document digitization in ERP,' in IEEE ICTC, 2024.     [4] O. H. Abdellatif et al., 'ERPA: Efficient RPA model integrating OCR & LLMs,' in IEEE MIUCC, 2024."
rp2.font.size = Pt(7.2)
rp2.font.color.rgb = RGBColor(71, 85, 105)

pptx_path = OUTPUT_DIR / "DocVault_Capstone_Project_Poster.pptx"
prs.save(str(pptx_path))
print(f"Generated PowerPoint Poster at {pptx_path}")
