import os
import base64
import subprocess
from pathlib import Path
import pptx
from pptx.util import Inches, Pt, Cm
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "Outputs"
POSTER_ASSETS = OUTPUT_DIR / "poster_assets"
POSTER_ASSETS.mkdir(parents=True, exist_ok=True)

def get_b64(path: Path) -> str:
    if path.exists():
        with open(path, "rb") as f:
            return f"data:image/png;base64,{base64.b64encode(f.read()).decode('utf-8')}"
    return ""

logo_b64 = get_b64(POSTER_ASSETS / "college_logo.png")
composite_b64 = get_b64(POSTER_ASSETS / "composite_system_outputs.png")
chart_b64 = get_b64(POSTER_ASSETS / "accuracy_ablation_chart.png")
cat_chart_b64 = get_b64(POSTER_ASSETS / "per_category_chart.png")

html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>DocVault - A2 Capstone Project Poster</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800;900&family=Inter:wght@300;400;500;600;700;800&family=Fira+Code:wght@400;500;600;700&display=swap');

  @page {{
    size: 2800px 1980px;
    margin: 0;
  }}

  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}

  body {{
    font-family: 'Inter', -apple-system, sans-serif;
    background: #E8F1F9;
    color: #0F172A;
    width: 2800px;
    height: 1980px;
    overflow: hidden;
    position: relative;
    padding: 20px 32px 20px 32px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  /* Top Curved Blue Banner */
  .bg-banner {{
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 275px;
    background: linear-gradient(135deg, #061B36 0%, #0B336B 35%, #1352A2 75%, #1A6FD6 100%);
    border-bottom: 5px solid #3B82F6;
    box-shadow: 0 8px 30px rgba(6, 27, 54, 0.35);
    z-index: 1;
  }}

  .header-content {{
    position: relative;
    z-index: 2;
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: 225px;
    padding: 0 16px;
    color: #FFFFFF;
  }}

  /* Left Logo Section */
  .logo-block {{
    display: flex;
    align-items: center;
    gap: 20px;
    width: 360px;
  }}

  .college-emblem {{
    width: 155px;
    height: 155px;
    object-fit: contain;
    background: #FFFFFF;
    border-radius: 50%;
    padding: 8px;
    border: 3.5px solid #93C5FD;
    box-shadow: 0 6px 20px rgba(0,0,0,0.35);
  }}

  .logo-text-title {{
    font-family: 'Montserrat', sans-serif;
    font-size: 25px;
    font-weight: 900;
    line-height: 1.15;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: #FFFFFF;
  }}

  .logo-text-subtitle {{
    font-size: 15px;
    font-weight: 600;
    color: #BAE6FD;
    margin-top: 4px;
    letter-spacing: 0.5px;
  }}

  /* Center Header Text */
  .header-main-text {{
    flex: 1;
    text-align: center;
    padding: 0 24px;
  }}

  .college-heading {{
    font-family: 'Montserrat', sans-serif;
    font-size: 38px;
    font-weight: 900;
    letter-spacing: 2px;
    text-transform: uppercase;
    color: #FFFFFF;
    text-shadow: 0 3px 6px rgba(0,0,0,0.4);
  }}

  .project-title-heading {{
    font-family: 'Montserrat', sans-serif;
    font-size: 30px;
    font-weight: 800;
    letter-spacing: 0.8px;
    color: #BAE6FD;
    margin-top: 5px;
    text-shadow: 0 2px 6px rgba(0,0,0,0.3);
  }}

  .header-meta-row1 {{
    font-size: 20px;
    font-weight: 700;
    color: #F0F9FF;
    margin-top: 8px;
    letter-spacing: 0.5px;
  }}

  .header-meta-row2 {{
    font-size: 17px;
    font-weight: 500;
    color: #E2E8F0;
    margin-top: 4px;
  }}

  .header-meta-row2 strong {{
    color: #FEF08A;
  }}

  .header-meta-row3 {{
    font-size: 16px;
    font-weight: 700;
    color: #93C5FD;
    margin-top: 4px;
    letter-spacing: 0.5px;
  }}

  /* Top Right QR Box */
  .qr-wrapper {{
    width: 210px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
  }}

  .qr-box {{
    width: 148px;
    height: 148px;
    background: #FFFFFF;
    border: 3.5px dashed #2563EB;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 8px;
    box-shadow: 0 6px 20px rgba(0,0,0,0.25);
  }}

  .qr-box svg {{
    width: 44px;
    height: 44px;
    fill: #2563EB;
    margin-bottom: 4px;
  }}

  .qr-box-text {{
    font-family: 'Montserrat', sans-serif;
    font-size: 13px;
    font-weight: 800;
    color: #1E3A8A;
    line-height: 1.2;
    text-transform: uppercase;
  }}

  .qr-label {{
    margin-top: 6px;
    font-family: 'Montserrat', sans-serif;
    font-size: 15px;
    font-weight: 800;
    color: #FFFFFF;
    letter-spacing: 0.5px;
    text-shadow: 0 2px 4px rgba(0,0,0,0.5);
  }}

  /* Ribbon Pill */
  .sub-ribbon-container {{
    position: relative;
    z-index: 3;
    margin-top: 8px;
    margin-bottom: 10px;
    display: flex;
    justify-content: center;
  }}

  .sub-ribbon {{
    background: linear-gradient(90deg, #F0F7FF 0%, #DBEAFE 50%, #F0F7FF 100%);
    border: 2.5px solid #3B82F6;
    border-radius: 35px;
    padding: 6px 50px;
    font-family: 'Montserrat', sans-serif;
    font-size: 20px;
    font-weight: 800;
    color: #1E3A8A;
    letter-spacing: 1.5px;
    box-shadow: 0 4px 14px rgba(30, 58, 138, 0.15);
  }}

  /* Main Grid */
  .main-grid {{
    position: relative;
    z-index: 2;
    display: grid;
    grid-template-columns: 1fr 1.25fr;
    gap: 18px;
    height: 1555px;
  }}

  .col {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    height: 100%;
  }}

  /* Universal Card Styles */
  .card {{
    background: #FFFFFF;
    border-radius: 14px;
    border: 2px solid #BFDBFE;
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}

  .card-header {{
    background: linear-gradient(90deg, #0C284A 0%, #174278 100%);
    color: #FFFFFF;
    font-family: 'Montserrat', sans-serif;
    font-size: 19px;
    font-weight: 800;
    padding: 9px 18px;
    letter-spacing: 0.6px;
    display: flex;
    align-items: center;
    gap: 10px;
    flex-shrink: 0;
  }}

  .card-body {{
    padding: 14px 18px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    flex: 1;
  }}

  /* Problem Statement Content */
  .problem-flex {{
    display: flex;
    align-items: center;
    gap: 18px;
    height: 100%;
  }}

  .bulb-circle {{
    width: 100px;
    height: 100px;
    flex-shrink: 0;
    background: linear-gradient(135deg, #FEF08A 0%, #F59E0B 100%);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 6px 18px rgba(245, 158, 11, 0.35);
  }}

  .problem-items-list {{
    display: flex;
    flex-direction: column;
    gap: 10px;
    flex: 1;
    justify-content: space-between;
  }}

  .p-item {{
    font-size: 15px;
    line-height: 1.42;
    color: #334155;
    background: #F8FAFC;
    padding: 10px 14px;
    border-radius: 8px;
    border-left: 5px solid #2563EB;
  }}

  .p-item strong {{
    color: #0F172A;
    font-weight: 700;
  }}

  /* Architecture & Ingestion */
  .arch-grid-quad {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    height: 100%;
  }}

  .arch-box {{
    background: #F8FAFC;
    border: 1.5px solid #CBD5E1;
    border-left: 5px solid #2563EB;
    border-radius: 8px;
    padding: 12px 14px;
    font-size: 14.5px;
    line-height: 1.4;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
  }}

  .arch-box-title {{
    font-family: 'Montserrat', sans-serif;
    font-size: 15px;
    font-weight: 800;
    color: #1E3A8A;
    margin-bottom: 6px;
    display: flex;
    align-items: center;
    gap: 6px;
  }}

  /* Algorithmic Methodology & Formulas */
  .methodology-container {{
    display: flex;
    flex-direction: column;
    gap: 12px;
    justify-content: space-between;
    flex: 1;
  }}

  .formula-grid {{
    display: grid;
    grid-template-columns: 1.25fr 1fr;
    gap: 12px;
  }}

  .formula-card {{
    background: #F0FDF4;
    border: 1.5px solid #BBF7D0;
    border-left: 5px solid #16A34A;
    border-radius: 8px;
    padding: 12px 14px;
    font-size: 14px;
    line-height: 1.38;
  }}

  .formula-title {{
    font-family: 'Montserrat', sans-serif;
    font-size: 15px;
    font-weight: 800;
    color: #14532D;
    margin-bottom: 6px;
  }}

  .math-code {{
    font-family: 'Fira Code', monospace;
    font-size: 14.5px;
    font-weight: 600;
    background: #DCFCE7;
    color: #065F46;
    padding: 5px 10px;
    border-radius: 6px;
    display: inline-block;
    margin: 4px 0 6px 0;
    border: 1px solid #86EFAC;
  }}

  .routing-tier-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 10px;
  }}

  .tier-pill {{
    border-radius: 8px;
    padding: 10px 12px;
    font-size: 13.5px;
    line-height: 1.35;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}

  .tier-green {{
    background: #ECFDF5;
    border: 1.5px solid #A7F3D0;
    border-left: 5px solid #059669;
  }}
  .tier-green strong {{ color: #047857; font-size: 14px; }}

  .tier-yellow {{
    background: #FFFBEB;
    border: 1.5px solid #FDE68A;
    border-left: 5px solid #D97706;
  }}
  .tier-yellow strong {{ color: #B45309; font-size: 14px; }}

  .tier-red {{
    background: #FEF2F2;
    border: 1.5px solid #FECACA;
    border-left: 5px solid #DC2626;
  }}
  .tier-red strong {{ color: #B91C1C; font-size: 14px; }}

  .specs-bar {{
    background: #EFF6FF;
    border: 1.5px solid #BFDBFE;
    border-radius: 8px;
    padding: 10px 16px;
    display: flex;
    justify-content: space-between;
    font-size: 14px;
    font-weight: 600;
    color: #1E3A8A;
    margin-top: 4px;
  }}

  .specs-bar span {{
    font-weight: 800;
    color: #2563EB;
  }}

  /* Results Section */
  .res-gallery-row {{
    display: grid;
    grid-template-columns: 1.15fr 0.95fr 0.9fr;
    gap: 12px;
  }}

  .res-thumb-card {{
    display: flex;
    flex-direction: column;
  }}

  .res-thumb-title {{
    font-family: 'Montserrat', sans-serif;
    font-size: 14px;
    font-weight: 800;
    color: #1E3A8A;
    text-align: center;
    background: #EFF6FF;
    padding: 6px 0;
    border-radius: 8px 8px 0 0;
    border: 1.5px solid #BFDBFE;
    border-bottom: none;
    text-transform: uppercase;
  }}

  .img-frame {{
    border: 1.5px solid #BFDBFE;
    border-radius: 0 0 8px 8px;
    overflow: hidden;
    height: 245px;
    background: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: center;
  }}

  .img-frame img {{
    width: 100%;
    height: 100%;
    object-fit: contain;
  }}

  /* Tables Grid in Results */
  .tables-dual-grid {{
    display: grid;
    grid-template-columns: 1.15fr 1.35fr;
    gap: 12px;
    margin-top: 8px;
  }}

  .sub-table-wrap {{
    display: flex;
    flex-direction: column;
  }}

  .table-caption-bar {{
    font-family: 'Montserrat', sans-serif;
    font-size: 14px;
    font-weight: 800;
    color: #FFFFFF;
    background: #1E3A8A;
    padding: 6px 12px;
    border-radius: 8px 8px 0 0;
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }}

  .mini-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
    background: #FFFFFF;
  }}

  .mini-table th {{
    background: #2563EB;
    color: #FFFFFF;
    font-weight: 700;
    padding: 6px 8px;
    text-align: center;
    border: 1px solid #1D4ED8;
    font-size: 12.5px;
  }}

  .mini-table td {{
    padding: 6px 8px;
    text-align: center;
    border: 1px solid #CBD5E1;
    font-weight: 600;
    color: #334155;
  }}

  .mini-table tr:nth-child(even) {{
    background: #F8FAFC;
  }}

  .mini-table tr.highlight-win {{
    background: #ECFDF5;
    color: #065F46;
    font-weight: 800;
  }}

  .mini-table tr.highlight-win td {{
    border-color: #A7F3D0;
    color: #047857;
  }}

  /* KPI Summary Strip */
  .kpi-strip {{
    background: linear-gradient(90deg, #EFF6FF 0%, #DBEAFE 50%, #EFF6FF 100%);
    border: 2px solid #60A5FA;
    border-radius: 8px;
    padding: 10px 16px;
    display: flex;
    justify-content: space-around;
    font-size: 15.5px;
    font-weight: 700;
    color: #1E3A8A;
    margin-top: 8px;
  }}

  .kpi-strip strong {{
    color: #059669;
    font-size: 16.5px;
  }}

  /* Bottom Split Row */
  .bottom-split-row {{
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 16px;
    height: 470px;
  }}

  /* Conclusion */
  .conc-content {{
    display: flex;
    gap: 16px;
    align-items: center;
    height: 100%;
  }}

  .target-circle {{
    width: 90px;
    height: 90px;
    flex-shrink: 0;
    background: linear-gradient(135deg, #3B82F6 0%, #1D4ED8 100%);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.35);
  }}

  .conc-bullets {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    font-size: 14.5px;
    line-height: 1.4;
    color: #334155;
    justify-content: space-between;
  }}

  .conc-bullets strong {{
    color: #0F172A;
  }}

  /* Key Impact */
  .impact-content {{
    display: flex;
    gap: 16px;
    align-items: center;
    height: 100%;
  }}

  .trophy-circle {{
    width: 90px;
    height: 90px;
    flex-shrink: 0;
    background: linear-gradient(135deg, #FBBF24 0%, #D97706 100%);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 14px rgba(217, 119, 6, 0.35);
  }}

  .impact-descriptions {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    font-size: 14.5px;
    line-height: 1.4;
    color: #1E293B;
    justify-content: space-between;
  }}

  .impact-title-highlight {{
    font-family: 'Montserrat', sans-serif;
    font-size: 17.5px;
    font-weight: 800;
    color: #B45309;
  }}

  .impact-badge-green {{
    font-family: 'Montserrat', sans-serif;
    font-size: 17.5px;
    font-weight: 800;
    color: #047857;
  }}

  /* Bottom Banner: References */
  .references-bar {{
    background: #FFFFFF;
    border-radius: 12px;
    border: 2px solid #BFDBFE;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
    padding: 10px 22px;
    display: flex;
    align-items: center;
    gap: 20px;
    height: 72px;
  }}

  .ref-pill {{
    background: linear-gradient(90deg, #0C284A 0%, #174278 100%);
    color: #FFFFFF;
    font-family: 'Montserrat', sans-serif;
    font-size: 17px;
    font-weight: 800;
    padding: 7px 20px;
    border-radius: 8px;
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }}

  .ref-grid-citations {{
    font-size: 13px;
    line-height: 1.38;
    color: #334155;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px 28px;
    flex: 1;
  }}

  .ref-row {{
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}

  .ref-row strong {{
    color: #1E3A8A;
  }}
</style>
</head>
<body>

  <!-- Top Blue Decorative Banner -->
  <div class="bg-banner"></div>

  <!-- Header Section -->
  <div class="header-content">
    <div class="logo-block">
      <img src="{logo_b64}" alt="PCCOE Emblem" class="college-emblem">
      <div>
        <div class="logo-text-title">PCCOE PUNE</div>
        <div class="logo-text-subtitle">An Autonomous Institute</div>
      </div>
    </div>

    <div class="header-main-text">
      <div class="college-heading">Pimpri Chinchwad College of Engineering, Pune</div>
      <div class="project-title-heading">DocVault: Intelligent Document Management System with Scan-Time Classification, Selective Prediction & Expiry Intelligence</div>
      <div class="header-meta-row1">Vaishnavi Kadam &nbsp;|&nbsp; Akshata Majgaonkar &nbsp;|&nbsp; Mayuresh Choudhary</div>
      <div class="header-meta-row2">Group No.: B-14 &nbsp;|&nbsp; <strong>Project Guides:</strong> Prof. Dr. Santwana Gudadhe, Prof. Archana Kadam &nbsp;|&nbsp; <strong>Industry Partner:</strong> Rajendra Suryawanshi (Singlesource)</div>
      <div class="header-meta-row3">Department of Computer Science & Engineering (AI & ML) &nbsp;|&nbsp; Academic Year 2026–27 Sem I</div>
    </div>

    <!-- Top Right Reserved Space for Video QR Code -->
    <div class="qr-wrapper">
      <div class="qr-box">
        <svg viewBox="0 0 24 24">
          <path d="M4 4h6v6H4V4zm2 2v2h2V6H6zm8-2h6v6h-6V4zm2 2v2h2V6h-2zM4 14h6v6H4v-6zm2 2v2h2v-2H6zm10-2h2v2h-2v-2zm-2 2h2v2h-2v-2zm4 0h2v2h-2v-2zm-2 2h2v2h-2v-2zm2 2h2v2h-2v-2z"/>
        </svg>
        <div class="qr-box-text">Paste Project<br>Video QR Here</div>
      </div>
      <div class="qr-label">Scan for Project Demo</div>
    </div>
  </div>

  <!-- Sub-Header Ribbon -->
  <div class="sub-ribbon-container">
    <div class="sub-ribbon">Multidisciplinary Minor (Generative AI) Capstone Project</div>
  </div>

  <!-- Main Grid (Left & Right Columns) -->
  <div class="main-grid">

    <!-- LEFT COLUMN -->
    <div class="col">
      <!-- 1. Problem Statement & Statutory Mandate -->
      <div class="card" style="height: 330px;">
        <div class="card-header">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 2C8.13 2 5 5.13 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.87-3.13-7-7-7zm-2 18h4v1c0 .55-.45 1-1 1h-2c-.55 0-1-.45-1-1v-1z"/>
          </svg>
          Problem Statement & Statutory Mandate
        </div>
        <div class="card-body">
          <div class="problem-flex">
            <div class="bulb-circle">
              <svg width="55" height="55" viewBox="0 0 24 24" fill="#B45309">
                <path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/>
              </svg>
            </div>
            <div class="problem-items-list">
              <div class="p-item"><strong>Heterogeneous Record Proliferation:</strong> Citizens, universities, and enterprises accumulate heterogeneous personal records (PAN, Aadhaar, marksheets, degree certificates, insurance policies, hospital bills) filed manually, causing inconsistent naming, misplaced files, and missed renewal deadlines.</div>
              <div class="p-item"><strong>Critical Privacy & DPDP Act 2023 Non-Compliance:</strong> Conventional cloud-hosted OCR and commercial LLM pipelines mandate uploading unredacted personal identifiers to cloud servers, introducing severe data leakage vulnerabilities under statutory privacy laws.</div>
              <div class="p-item"><strong>Hardware-Software Sensing Void:</strong> Modern document pipelines discard scan-time physical dimensions captured by hardware, while ML classifiers lack an operational reject policy, causing unmonitored misfiling of low-confidence scans.</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 2. System Architecture & Multi-Tier Ingestion -->
      <div class="card" style="height: 480px;">
        <div class="card-header">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
            <path d="M19.43 12.98c.04-.32.07-.64.07-.98s-.03-.66-.07-.98l2.11-1.65c.19-.15.24-.42.12-.64l-2-3.46c-.12-.22-.39-.3-.61-.22l-2.49 1c-.52-.4-1.08-.73-1.69-.98l-.38-2.65C14.46 2.18 14.25 2 14 2h-4c-.25 0-.46.18-.49.42l-.38 2.65c-.61.25-1.17.59-1.69.98l-2.49-1c-.23-.09-.49 0-.61.22l-2 3.46c-.13.22-.07.49.12.64l2.11 1.65c-.04.32-.07.65-.07.98s.03.66.07.98l-2.11 1.65c-.19.15-.24.42-.12.64l2 3.46c.12.22.39.3.61.22l2.49-1c.52.4 1.08.73 1.69.98l.38 2.65c.03.24.24.42.49.42h4c.25 0 .46-.18.49-.42l.38-2.65c.61-.25 1.17-.59 1.69-.98l2.49 1c.23.09.49 0 .61-.22l2-3.46c.12-.22.07-.49-.12-.64l-2.11-1.65zM12 15.5c-1.93 0-3.5-1.57-3.5-3.5s1.57-3.5 3.5-3.5 3.5 1.57 3.5 3.5-1.57 3.5-3.5 3.5z"/>
          </svg>
          System Architecture & Multi-Tier Ingestion
        </div>
        <div class="card-body">
          <div class="arch-grid-quad">
            <div class="arch-box">
              <div class="arch-box-title">
                <span>1. Multi-Tier Client Ingestion</span>
              </div>
              Local Folder Watcher (Watchdog event polling), WIA/TWAIN scanner direct acquisition, Mobile Companion PWA (HTML5 camera capture with WebRTC), and Google Drive sync (Chrome MV3).
            </div>
            <div class="arch-box">
              <div class="arch-box-title">
                <span>2. Hybrid OCR & Extraction</span>
              </div>
              Sub-millisecond PyMuPDF vector extraction for digital PDFs (&lt;0.1 ms); PaddleOCR 2.7 primary neural OCR with automatic Tesseract 5.3 fallback for noisy and degraded scans.
            </div>
            <div class="arch-box">
              <div class="arch-box-title">
                <span>3. Scan-Time Physical Sensing</span>
              </div>
              Realises Indian Patent 489839 claim by computing true millimetric dimensions from scan DPI (<code style="font-family:'Fira Code';font-size:12px;">L_mm = (L_px/DPI)*25.4</code>), instantly separating ISO ID-1 cards from ISO A4 academic certificates.
            </div>
            <div class="arch-box">
              <div class="arch-box-title">
                <span>4. Enterprise Security at Rest</span>
              </div>
              Protected by Windows DPAPI (<code style="font-family:'Fira Code';font-size:12px;">CryptProtectData</code>), SQLite FTS5 full-text indexing with BM25 ranking, and loopback-bound constant-time token authentication.
            </div>
          </div>
        </div>
      </div>

      <!-- 3. Algorithmic Methodology & Patent Formulations -->
      <div class="card" style="height: 700px;">
        <div class="card-header">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
            <path d="M9.4 16.6L4.8 12l4.6-4.6L8 6l-6 6 6 6 1.4-1.4zm5.2 0l4.6-4.6-4.6-4.6L16 6l6 6-6 6-1.4-1.4z"/>
          </svg>
          Algorithmic Methodology & Formulations (Patent 489839)
        </div>
        <div class="card-body">
          <div class="methodology-container">
            <div class="formula-grid">
              <!-- Evidence Scoring -->
              <div class="formula-card">
                <div class="formula-title">Multi-Signal Evidence Scoring</div>
                <div class="math-code">S(c) = ∑ w_k·K_k + w_r·R + w_s·S_size - P_amb</div>
                <div>Combines matched keywords (<code style="font-family:'Fira Code';font-size:12px;">K_k</code>), regex syntax (<code style="font-family:'Fira Code';font-size:12px;">R</code>), physical dimension score (<code style="font-family:'Fira Code';font-size:12px;">S_size</code>), and ambiguity distance penalty.</div>
              </div>
              <!-- Physical Dimension -->
              <div class="formula-card">
                <div class="formula-title">Physical Dimension Normalisation</div>
                <div class="math-code">L_mm = (L_px / DPI) × 25.4</div>
                <div>Calculates true metric size to resolve ID-1 cards (85.6×54mm: PAN, Aadhaar) from A4 pages (210×297mm: Marksheet, Bill).</div>
              </div>
            </div>

            <!-- Selective Prediction Policy -->
            <div class="routing-tier-grid">
              <div class="tier-pill tier-green">
                <strong>GREEN TIER (Score ≥ 0.82)</strong>
                <span>Autonomous auto-filing, structured auto-naming (<code style="font-family:'Fira Code';font-size:12px;">Category_Entity_Date.ext</code>), and directory routing.</span>
              </div>
              <div class="tier-pill tier-yellow">
                <strong>YELLOW TIER (0.55 ≤ Score &lt; 0.82)</strong>
                <span>Staging in directory with verification metadata flag for human confirmation.</span>
              </div>
              <div class="tier-pill tier-red">
                <strong>RED TIER (Score &lt; 0.55)</strong>
                <span>Quarantined in Human Review Queue; user corrections feedback into learned vocabulary.</span>
              </div>
            </div>

            <!-- DPDP & Validation -->
            <div style="background:#F8FAFC; border:1.5px solid #CBD5E1; border-radius:8px; padding:10px 14px; font-size:14px; line-height:1.4;">
              <strong>Checksum & DPDP Act Compliance:</strong> Evaluates Verhoeff dihedral ($D_5$) algorithmic checksums on 12-digit Aadhaar to discard counterfeit IDs, validates 10-char PAN entity syntax, and generates <strong>8-digit masked Aadhaar (<code style="font-family:'Fira Code';font-size:12.5px;">XXXX-XXXX-1234</code>)</strong> with dynamic purpose watermarking and tamper-evident SHA-256 verification QR code.
            </div>
          </div>

          <div class="specs-bar">
            <div>FastAPI Loopback: <span>127.0.0.1:8000</span></div>
            <div>Full-Text Engine: <span>SQLite FTS5 + BM25</span></div>
            <div>Encryption: <span>Windows DPAPI</span></div>
            <div>Regression Suite: <span>138/138 Passed (18.38s)</span></div>
          </div>
        </div>
      </div>
    </div>

    <!-- RIGHT COLUMN -->
    <div class="col">
      <!-- 4. Results and Discussion -->
      <div class="card" style="height: 1045px;">
        <div class="card-header">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
            <path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zM9 17H7v-7h2v7zm4 0h-2V7h2v10zm4 0h-2v-4h2v4z"/>
          </svg>
          Results and Discussion (Empirical Verification on N=39 Benchmark)
        </div>
        <div class="card-body">
          <!-- Gallery of Visuals -->
          <div class="res-gallery-row">
            <div class="res-thumb-card">
              <div class="res-thumb-title">Production Clients (3 Tiers)</div>
              <div class="img-frame">
                <img src="{composite_b64}" alt="Production 3 Tiers">
              </div>
            </div>
            <div class="res-thumb-card">
              <div class="res-thumb-title">Ablation Performance</div>
              <div class="img-frame">
                <img src="{chart_b64}" alt="Ablation Chart">
              </div>
            </div>
            <div class="res-thumb-card">
              <div class="res-thumb-title">Per-Category F1-Scores</div>
              <div class="img-frame">
                <img src="{cat_chart_b64}" alt="Category F1 Chart">
              </div>
            </div>
          </div>

          <!-- Dual Tables -->
          <div class="tables-dual-grid">
            <!-- Table 1: Ablation -->
            <div class="sub-table-wrap">
              <div class="table-caption-bar">Feature Set Ablation Study (N = 39)</div>
              <table class="mini-table">
                <thead>
                  <tr>
                    <th>Configuration</th>
                    <th>Accuracy</th>
                    <th>Macro-F1</th>
                    <th>GREEN Err.</th>
                    <th>Review</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td style="text-align:left;">Model A (Rules Only)</td>
                    <td>84.6%</td>
                    <td>82.1%</td>
                    <td>7.1%</td>
                    <td>38.5%</td>
                  </tr>
                  <tr>
                    <td style="text-align:left;">Model B (Rules + Size)</td>
                    <td>92.3%</td>
                    <td>90.5%</td>
                    <td>3.6%</td>
                    <td>30.8%</td>
                  </tr>
                  <tr class="highlight-win">
                    <td style="text-align:left;"><strong>Model C (All Features)</strong></td>
                    <td><strong>97.4%</strong></td>
                    <td><strong>96.1%</strong></td>
                    <td><strong>0.0%</strong></td>
                    <td><strong>28.2%</strong></td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- Table 2: Category Breakdown -->
            <div class="sub-table-wrap">
              <div class="table-caption-bar">Per-Category Empirical Breakdown</div>
              <table class="mini-table">
                <thead>
                  <tr>
                    <th>Category</th>
                    <th>N</th>
                    <th>Acc.</th>
                    <th>Auto-File</th>
                    <th>Key Verification</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td style="text-align:left;">PAN Card</td>
                    <td>6</td>
                    <td>100%</td>
                    <td>100.0%</td>
                    <td>ISO ID-1 + Entity Syntax</td>
                  </tr>
                  <tr>
                    <td style="text-align:left;">Aadhaar Card</td>
                    <td>6</td>
                    <td>100%</td>
                    <td>83.3%</td>
                    <td>Verhoeff D5 Checksum</td>
                  </tr>
                  <tr>
                    <td style="text-align:left;">Passport &amp; DL</td>
                    <td>10</td>
                    <td>100%</td>
                    <td>80.0%</td>
                    <td>MRZ Syntax &amp; State Regex</td>
                  </tr>
                  <tr>
                    <td style="text-align:left;">Marksheet &amp; Degree</td>
                    <td>6</td>
                    <td>100%</td>
                    <td>66.7%</td>
                    <td>A4 Dimension Disambiguation</td>
                  </tr>
                  <tr>
                    <td style="text-align:left;">Insurance &amp; Bills</td>
                    <td>11</td>
                    <td>90.9%</td>
                    <td>54.5%</td>
                    <td>Dual Expiry + FTS5 BM25</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- KPI Summary Strip -->
          <div class="kpi-strip">
            <div>Auto-File Rate: <strong>71.8% (28/39)</strong></div>
            <div>GREEN Error Rate: <strong>0.000 (0.0% Misfiles)</strong></div>
            <div>Median Latency: <strong>0.111 s / doc</strong></div>
            <div>Security Health: <strong>98% (A+ Grade)</strong></div>
            <div>Regression Suite: <strong>138/138 Passed</strong></div>
          </div>
        </div>
      </div>

      <!-- Bottom Split Row: Conclusion & Key Outcome -->
      <div class="bottom-split-row">
        <!-- Conclusion -->
        <div class="card">
          <div class="card-header">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
              <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.42 0-8-3.58-8-8s3.58-8 8-8 8 3.58 8 8-3.58 8-8 8zm0-14c-3.31 0-6 2.69-6 6s2.69 6 6 6 6-2.69 6-6-2.69-6-6-6zm0 10c-2.21 0-4-1.79-4-4s1.79-4 4-4 4 1.79 4 4-1.79 4-4 4z"/>
            </svg>
            Conclusion &amp; Future Scope
          </div>
          <div class="card-body">
            <div class="conc-content">
              <div class="target-circle">
                <svg width="45" height="45" viewBox="0 0 24 24" fill="#FFFFFF">
                  <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 17.93c-3.95-.49-7-3.85-7-7.93 0-.62.08-1.21.21-1.79L9 15v1c0 1.1.9 2 2 2v1.93zm6.9-2.54c-.26-.81-1-1.39-1.9-1.39h-1v-3c0-.55-.45-1-1-1H8v-2h2c.55 0 1-.45 1-1V7h2c1.1 0 2-.9 2-2v-.41c2.93 1.19 5 4.06 5 7.41 0 2.08-.8 3.97-2.1 5.39z"/>
                </svg>
              </div>
              <div class="conc-bullets">
                <div><strong>Statutory Patent Realisation:</strong> Successfully realised Indian Patent 489839 in software with a production 3-tier architecture (Flutter Desktop, Mobile PWA, Chrome MV3).</div>
                <div><strong>Inventive Step Proven:</strong> Proved physical scan dimension fusion grants a <strong>+7.7% accuracy boost</strong> and reduces human review load by 20.0%, while checksums eliminate misfiling.</div>
                <div><strong>Privacy Compliance:</strong> Automated Purpose Redaction and SHA-256 QR watermarking satisfy statutory DPDP Act 2023 requirements.</div>
                <div><strong>Roadmap:</strong> Hardware-agnostic DPI normalization for uncalibrated phone sensors and on-device Indic language OCR models.</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Key Project Outcome / Impact -->
        <div class="card">
          <div class="card-header">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
              <path d="M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94A5.01 5.01 0 0011 15.9V19H7v2h10v-2h-4v-3.1a5.01 5.01 0 003.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2zM5 8V7h2v3.82C5.84 10.4 5 9.3 5 8zm14 0c0 1.3-.84 2.4-2 2.82V7h2v1z"/>
            </svg>
            Key Project Outcome / Impact
          </div>
          <div class="card-body">
            <div class="impact-content">
              <div class="trophy-circle">
                <svg width="45" height="45" viewBox="0 0 24 24" fill="#FFFFFF">
                  <path d="M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94A5.01 5.01 0 0011 15.9V19H7v2h10v-2h-4v-3.1a5.01 5.01 0 003.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2z"/>
                </svg>
              </div>
              <div class="impact-descriptions">
                <div class="impact-title-highlight">97.4% Accuracy &amp; 0.0% False Automation</div>
                <div>Guaranteed zero misfiled records in autonomous tier across 39 multi-generational benchmark documents (8 personas, 4 age tiers).</div>
                <div class="impact-badge-green">100% Local-First Zero-Cloud Leakage</div>
                <div>Enterprise Vault Health Scorecard of <strong>98% (A+ Grade)</strong> with statutory DPDP Act compliance and proactive dual-tier expiry intelligence.</div>
                <div style="font-size:13px; color:#475569; margin-top:2px;">Production-grade regression test suite with <strong>138/138 passed tests</strong> running locally in 18.38s.</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

  </div>

  <!-- Bottom Banner: References -->
  <div class="references-bar">
    <div class="ref-pill">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
        <path d="M18 2H6c-1.1 0-2 .9-2 2v16c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zM6 4h5v8l-2.5-1.5L6 12V4z"/>
      </svg>
      References
    </div>
    <div class="ref-grid-citations">
      <div class="ref-row">[1] <strong>A. R. Suryawanshi</strong>, "Electronic document management system and method," Indian Patent 489839, granted Dec. 27, 2023.</div>
      <div class="ref-row">[2] <strong>R. Pandey, S. K. Singh, P. Sharma</strong>, "Intelligent DMS using hybrid OCR &amp; NLP," in <em>IEEE ICAC3</em>, 2023.</div>
      <div class="ref-row">[3] <strong>T. Lee, G. Kim, H. Ahn et al.</strong>, "Integrating OCR and LLMs for enhanced document digitization in ERP," in <em>IEEE ICTC</em>, 2024.</div>
      <div class="ref-row">[4] <strong>O. H. Abdellatif, A. N. Hassan, A. Hamdi</strong>, "ERPA: Efficient RPA model integrating OCR &amp; LLMs," in <em>IEEE MIUCC</em>, 2024.</div>
      <div class="ref-row">[5] <strong>D. Silva &amp; C. Coutinho</strong>, "Cloud-based documental management system: A bibliometric review," in <em>IEEE ISMSIT</em>, 2024.</div>
    </div>
  </div>

</body>
</html>
"""

html_a2_path = OUTPUT_DIR / "DocVault_Capstone_Project_Poster_A2.html"
with open(html_a2_path, "w", encoding="utf-8") as f:
    f.write(html_content)
print(f"Generated enriched A2 HTML Poster at: {html_a2_path}")

# =========================================================================
# Generate A2 PowerPoint Poster Presentation (.pptx)
# A2 Dimensions: 59.4 cm x 42.0 cm (Landscape)
# =========================================================================
prs = pptx.Presentation()
prs.slide_width = Cm(59.4)
prs.slide_height = Cm(42.0)

blank_layout = prs.slide_layouts[6]
slide = prs.slides.add_slide(blank_layout)

# Color Palette
DARK_NAVY = RGBColor(6, 27, 54)
ROYAL_BLUE = RGBColor(19, 82, 162)
ACCENT_BLUE = RGBColor(59, 130, 246)
LIGHT_BG = RGBColor(232, 241, 249)
WHITE = RGBColor(255, 255, 255)
TEXT_DARK = RGBColor(15, 23, 42)
GREEN_ACCENT = RGBColor(5, 150, 105)
AMBER_ACCENT = RGBColor(180, 83, 9)

# 1. Background
bg_shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Cm(59.4), Cm(42.0))
bg_shape.fill.solid()
bg_shape.fill.fore_color.rgb = LIGHT_BG
bg_shape.line.fill.background()

# 2. Header Banner
head_shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Cm(59.4), Cm(6.5))
head_shape.fill.solid()
head_shape.fill.fore_color.rgb = DARK_NAVY
head_shape.line.color.rgb = ACCENT_BLUE
head_shape.line.width = Pt(3)

# College Emblem in Header
logo_path = POSTER_ASSETS / "college_logo.png"
if logo_path.exists():
    slide.shapes.add_picture(str(logo_path), Cm(1.2), Cm(0.5), width=Cm(5.2), height=Cm(5.2))

# Header Central Text
txBox = slide.shapes.add_textbox(Cm(6.8), Cm(0.3), Cm(44.0), Cm(5.8))
tf = txBox.text_frame
tf.word_wrap = True
tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0

p0 = tf.paragraphs[0]
p0.text = "PIMPRI CHINCHWAD COLLEGE OF ENGINEERING, PUNE"
p0.font.size = Pt(26)
p0.font.bold = True
p0.font.color.rgb = WHITE
p0.alignment = PP_ALIGN.CENTER

p1 = tf.add_paragraph()
p1.text = "DocVault: Intelligent Document Management System with Scan-Time Classification, Selective Prediction & Expiry Intelligence"
p1.font.size = Pt(20)
p1.font.bold = True
p1.font.color.rgb = RGBColor(186, 230, 253)
p1.alignment = PP_ALIGN.CENTER

p2 = tf.add_paragraph()
p2.text = "Vaishnavi Kadam  |  Akshata Majgaonkar  |  Mayuresh Choudhary"
p2.font.size = Pt(15)
p2.font.bold = True
p2.font.color.rgb = WHITE
p2.alignment = PP_ALIGN.CENTER

p3 = tf.add_paragraph()
p3.text = "Group No.: B-14  |  Project Guides: Prof. Dr. Santwana Gudadhe, Prof. Archana Kadam  |  Industry Partner: Rajendra Suryawanshi (Singlesource)"
p3.font.size = Pt(13)
p3.font.color.rgb = RGBColor(226, 232, 240)
p3.alignment = PP_ALIGN.CENTER

p4 = tf.add_paragraph()
p4.text = "Department of Computer Science and Engineering (AI & ML)  |  Academic Year 2026-27 Sem I"
p4.font.size = Pt(12.5)
p4.font.bold = True
p4.font.color.rgb = ACCENT_BLUE
p4.alignment = PP_ALIGN.CENTER

# QR Code Box in Top Right (User's specific instruction)
qr_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(51.8), Cm(0.5), Cm(6.2), Cm(5.0))
qr_box.fill.solid()
qr_box.fill.fore_color.rgb = WHITE
qr_box.line.color.rgb = RGBColor(37, 99, 235)
qr_box.line.width = Pt(2.5)
qr_tf = qr_box.text_frame
qr_tf.margin_top = Cm(0.8)
qr_p = qr_tf.paragraphs[0]
qr_p.text = "[ Space for\nVideo QR Code ]"
qr_p.font.size = Pt(13.5)
qr_p.font.bold = True
qr_p.font.color.rgb = RGBColor(37, 99, 235)
qr_p.alignment = PP_ALIGN.CENTER

qr_lbl = slide.shapes.add_textbox(Cm(51.0), Cm(5.6), Cm(7.8), Cm(0.9))
qr_lbl_p = qr_lbl.text_frame.paragraphs[0]
qr_lbl_p.text = "Scan for Project Demo"
qr_lbl_p.font.size = Pt(11.5)
qr_lbl_p.font.bold = True
qr_lbl_p.font.color.rgb = WHITE
qr_lbl_p.alignment = PP_ALIGN.CENTER

# Sub-Header Ribbon Pill
ribbon = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(15.5), Cm(6.9), Cm(28.4), Cm(1.0))
ribbon.fill.solid()
ribbon.fill.fore_color.rgb = RGBColor(239, 246, 255)
ribbon.line.color.rgb = ACCENT_BLUE
ribbon.line.width = Pt(1.5)
r_p = ribbon.text_frame.paragraphs[0]
r_p.text = "Multidisciplinary Minor (Generative AI) Capstone Project"
r_p.font.size = Pt(15)
r_p.font.bold = True
r_p.font.color.rgb = RGBColor(30, 58, 138)
r_p.alignment = PP_ALIGN.CENTER

def create_a2_card(left_cm, top_cm, width_cm, height_cm, title):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(left_cm), Cm(top_cm), Cm(width_cm), Cm(height_cm))
    card.fill.solid()
    card.fill.fore_color.rgb = WHITE
    card.line.color.rgb = RGBColor(191, 219, 254)
    card.line.width = Pt(1.5)

    head = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(left_cm), Cm(top_cm), Cm(width_cm), Cm(1.2))
    head.fill.solid()
    head.fill.fore_color.rgb = DARK_NAVY
    head.line.fill.background()
    hp = head.text_frame.paragraphs[0]
    hp.text = "   " + title
    hp.font.size = Pt(15)
    hp.font.bold = True
    hp.font.color.rgb = WHITE
    hp.alignment = PP_ALIGN.LEFT
    return card

# 1. Problem Statement Card
create_a2_card(1.2, 8.2, 26.5, 7.2, "Problem Statement & Statutory Mandate")
ps_box = slide.shapes.add_textbox(Cm(1.8), Cm(9.6), Cm(25.2), Cm(5.5))
ps_tf = ps_box.text_frame
ps_tf.word_wrap = True
ps_bullets = [
    ("Heterogeneous Record Disorder: ", "Citizens, universities, and SMEs handle diverse records (PAN, Aadhaar, marksheets, degree certificates, insurance policies, hospital bills) filed manually, causing inconsistent naming, misplaced files, and missed renewal deadlines."),
    ("Critical Privacy & DPDP Act 2023 Non-Compliance: ", "Conventional cloud-hosted OCR and commercial LLM pipelines mandate uploading unredacted personal identifiers to cloud servers, introducing severe data leakage vulnerabilities under statutory privacy laws."),
    ("Hardware-Software Sensing Void: ", "Modern document pipelines discard scan-time physical dimensions captured by hardware, while ML classifiers lack an operational reject policy, causing unmonitored misfiling of low-confidence scans.")
]
for idx, (b_bold, b_text) in enumerate(ps_bullets):
    p = ps_tf.paragraphs[0] if idx == 0 else ps_tf.add_paragraph()
    r1 = p.add_run()
    r1.text = "• " + b_bold
    r1.font.bold = True
    r1.font.size = Pt(12.5)
    r1.font.color.rgb = TEXT_DARK
    r2 = p.add_run()
    r2.text = b_text
    r2.font.size = Pt(12)
    r2.font.color.rgb = RGBColor(71, 85, 105)

# 2. Architecture and Ingestion Card
create_a2_card(1.2, 15.8, 26.5, 9.8, "System Architecture & Ingestion Flow")
am_box = slide.shapes.add_textbox(Cm(1.8), Cm(17.2), Cm(25.2), Cm(8.0))
am_tf = am_box.text_frame
am_tf.word_wrap = True
am_points = [
    ("1. Multi-Tier Ingestion Clients: ", "Local Folder Watcher (Watchdog event polling), WIA/TWAIN scanner direct acquisition, Mobile Companion PWA (HTML5 camera capture), and Google Drive sync (Chrome MV3)."),
    ("2. Hybrid OCR & Extraction: ", "Sub-millisecond PyMuPDF vector extraction for digital PDFs; PaddleOCR 2.7 primary neural OCR with automatic Tesseract 5.3 fallback for noisy scans."),
    ("3. Scan-Time Physical Sensing (Patent 489839): ", "Computes true metric dimensions from scan DPI (L_mm = (L_px / DPI) * 25.4), instantly separating ISO ID-1 cards from ISO A4 academic certificates."),
    ("4. Enterprise Protection at Rest: ", "Windows DPAPI (CryptProtectData) protects SQLite FTS5 database, OAuth tokens, and document stores at rest; local-first zero cloud leakage.")
]
for idx, (b_bold, b_text) in enumerate(am_points):
    p = am_tf.paragraphs[0] if idx == 0 else am_tf.add_paragraph()
    r1 = p.add_run()
    r1.text = "• " + b_bold
    r1.font.bold = True
    r1.font.size = Pt(12.5)
    r1.font.color.rgb = ROYAL_BLUE
    r2 = p.add_run()
    r2.text = b_text
    r2.font.size = Pt(12)
    r2.font.color.rgb = RGBColor(51, 65, 85)

# 3. Algorithmic Methodology Card
create_a2_card(1.2, 26.0, 26.5, 11.2, "Algorithmic Methodology & Formulations")
alg_box = slide.shapes.add_textbox(Cm(1.8), Cm(27.4), Cm(25.2), Cm(9.4))
alg_tf = alg_box.text_frame
alg_tf.word_wrap = True
alg_points = [
    ("Multi-Signal Evidence Scoring: ", "S(c) = ∑ w_k·K_k + w_r·R + w_s·S_size - P_amb combining keywords, regex syntax, physical size, and ambiguity penalties."),
    ("Physical Dimension Normalisation: ", "L_mm = (L_px / DPI) × 25.4 resolves ISO ID-1 cards (85.6×54mm: PAN/Aadhaar) from ISO A4 forms (210×297mm)."),
    ("Selective Prediction Policy: ", "GREEN (Score >= 0.82: Auto-file), YELLOW (0.55 <= Score < 0.82: Human Verify flag), RED (< 0.55: Review Queue)."),
    ("Algorithmic Validation & DPDP Act: ", "Verhoeff dihedral D5 checksum verification on Aadhaar, PAN alphanumeric syntax, automated 8-digit masking, and dynamic SHA-256 QR verification badge.")
]
for idx, (b_bold, b_text) in enumerate(alg_points):
    p = alg_tf.paragraphs[0] if idx == 0 else alg_tf.add_paragraph()
    r1 = p.add_run()
    r1.text = "• " + b_bold
    r1.font.bold = True
    r1.font.size = Pt(12.5)
    r1.font.color.rgb = GREEN_ACCENT
    r2 = p.add_run()
    r2.text = b_text
    r2.font.size = Pt(12)
    r2.font.color.rgb = RGBColor(51, 65, 85)

# 4. Results and Discussion Card
create_a2_card(28.5, 8.2, 29.7, 18.8, "Results and Discussion (Empirical Verification on N=39)")

# Composite output preview image
if (POSTER_ASSETS / "composite_system_outputs.png").exists():
    slide.shapes.add_picture(str(POSTER_ASSETS / "composite_system_outputs.png"), Cm(29.2), Cm(9.8), width=Cm(9.2), height=Cm(6.2))

# Ablation Chart Image
if (POSTER_ASSETS / "accuracy_ablation_chart.png").exists():
    slide.shapes.add_picture(str(POSTER_ASSETS / "accuracy_ablation_chart.png"), Cm(38.8), Cm(9.8), width=Cm(9.4), height=Cm(6.2))

# Category Chart Image
if (POSTER_ASSETS / "per_category_chart.png").exists():
    slide.shapes.add_picture(str(POSTER_ASSETS / "per_category_chart.png"), Cm(48.6), Cm(9.8), width=Cm(9.0), height=Cm(6.2))

# Performance Table 1 (Ablation)
tab_shape = slide.shapes.add_table(4, 5, Cm(29.2), Cm(16.5), Cm(13.8), Cm(5.0))
t = tab_shape.table
col_w = [Cm(4.6), Cm(2.3), Cm(2.3), Cm(2.3), Cm(2.3)]
for i, w in enumerate(col_w):
    t.columns[i].width = w

table_entries = [
    ["Configuration", "Accuracy", "Macro-F1", "GREEN Err.", "Review"],
    ["Model A (Rules Only)", "84.6%", "82.1%", "7.1%", "38.5%"],
    ["Model B (Rules + Size)", "92.3%", "90.5%", "3.6%", "30.8%"],
    ["Model C (All Features)", "97.4%", "96.1%", "0.0%", "28.2%"]
]
for r_i, row in enumerate(table_entries):
    for c_i, val in enumerate(row):
        cell = t.cell(r_i, c_i)
        cell.text = val
        cp = cell.text_frame.paragraphs[0]
        cp.alignment = PP_ALIGN.CENTER
        cp.font.size = Pt(10.5)
        if r_i == 0:
            cp.font.bold = True
            cp.font.color.rgb = WHITE
            cell.fill.solid()
            cell.fill.fore_color.rgb = ROYAL_BLUE
        elif r_i == 3:
            cp.font.bold = True
            cp.font.color.rgb = GREEN_ACCENT
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(236, 253, 245)
        else:
            cp.font.color.rgb = TEXT_DARK

# Performance Table 2 (Category Breakdown)
tab_shape2 = slide.shapes.add_table(6, 4, Cm(43.5), Cm(16.5), Cm(14.0), Cm(5.0))
t2 = tab_shape2.table
col_w2 = [Cm(4.0), Cm(1.8), Cm(2.4), Cm(5.8)]
for i, w in enumerate(col_w2):
    t2.columns[i].width = w

table_entries2 = [
    ["Category", "N", "Accuracy", "Key Verification"],
    ["PAN Card", "6", "100%", "ISO ID-1 + Entity Syntax"],
    ["Aadhaar Card", "6", "100%", "Verhoeff D5 Checksum"],
    ["Passport & DL", "10", "100%", "MRZ Syntax & State Regex"],
    ["Marksheet & Degree", "6", "100%", "A4 Dimension Disambiguation"],
    ["Insurance & Bills", "11", "90.9%", "Dual Expiry + FTS5 BM25"]
]
for r_i, row in enumerate(table_entries2):
    for c_i, val in enumerate(row):
        cell = t2.cell(r_i, c_i)
        cell.text = val
        cp = cell.text_frame.paragraphs[0]
        cp.alignment = PP_ALIGN.CENTER
        cp.font.size = Pt(10)
        if r_i == 0:
            cp.font.bold = True
            cp.font.color.rgb = WHITE
            cell.fill.solid()
            cell.fill.fore_color.rgb = DARK_NAVY
        else:
            cp.font.color.rgb = TEXT_DARK

# KPI Banner in Results
kpi_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(29.2), Cm(22.0), Cm(28.3), Cm(1.3))
kpi_box.fill.solid()
kpi_box.fill.fore_color.rgb = RGBColor(239, 246, 255)
kpi_box.line.color.rgb = ACCENT_BLUE
kpi_box.line.width = Pt(1.5)
kp = kpi_box.text_frame.paragraphs[0]
kp.text = "Auto-Filing: 71.8% (28/39)  |  GREEN Error: 0.000 (0.0% Misfiles)  |  Median Latency: 0.111 s  |  Tests: 138/138 Passed"
kp.font.size = Pt(13)
kp.font.bold = True
kp.font.color.rgb = RGBColor(30, 58, 138)
kp.alignment = PP_ALIGN.CENTER

# 5. Conclusion Card
create_a2_card(28.5, 27.4, 14.5, 9.8, "Conclusion & Future Scope")
conc_box = slide.shapes.add_textbox(Cm(29.2), Cm(28.8), Cm(13.2), Cm(8.0))
conc_tf = conc_box.text_frame
conc_tf.word_wrap = True
c_bullets = [
    ("Statutory Patent Realisation: ", "Successfully realised Indian Patent 489839 into an operational software architecture spanning Flutter Desktop, Mobile PWA, and Chrome MV3."),
    ("Inventive Step Validation: ", "Empirically demonstrated physical scan dimensions boost accuracy by +7.7% and cut review effort by 20.0%, while checksum validation eliminates false automation."),
    ("Privacy & Lifecycle Intelligence: ", "Integrated Purpose-Bound Redacted Sharing (DPDP Act 2023 compliant) with SHA-256 QR authentication and proactive dual-tier expiry alerts."),
    ("Operational Roadmap: ", "Hardware-agnostic DPI normalization for uncalibrated phone sensors and on-device Indic OCR models.")
]
for idx, (b_bold, b_text) in enumerate(c_bullets):
    p = conc_tf.paragraphs[0] if idx == 0 else conc_tf.add_paragraph()
    r1 = p.add_run()
    r1.text = "• " + b_bold
    r1.font.bold = True
    r1.font.size = Pt(11.5)
    r1.font.color.rgb = TEXT_DARK
    r2 = p.add_run()
    r2.text = b_text
    r2.font.size = Pt(11)
    r2.font.color.rgb = RGBColor(71, 85, 105)

# 6. Key Project Outcome / Impact Card
create_a2_card(43.7, 27.4, 14.5, 9.8, "Key Project Outcome / Impact")
imp_box = slide.shapes.add_textbox(Cm(44.4), Cm(28.8), Cm(13.2), Cm(8.0))
imp_tf = imp_box.text_frame
imp_tf.word_wrap = True

p_i1 = imp_tf.paragraphs[0]
r_a1 = p_i1.add_run()
r_a1.text = "97.4% Accuracy & 0.0% False Automation\n"
r_a1.font.bold = True
r_a1.font.size = Pt(13.5)
r_a1.font.color.rgb = AMBER_ACCENT

r_a2 = p_i1.add_run()
r_a2.text = "Achieved zero misfiled documents in the autonomous tier across 39 multi-generational benchmark documents (8 personas, 4 age tiers).\n\n"
r_a2.font.size = Pt(11.5)
r_a2.font.color.rgb = TEXT_DARK

p_i2 = imp_tf.add_paragraph()
r_a3 = p_i2.add_run()
r_a3.text = "100% Local-First Zero-Cloud Leakage\n"
r_a3.font.bold = True
r_a3.font.size = Pt(13.5)
r_a3.font.color.rgb = GREEN_ACCENT

r_a4 = p_i2.add_run()
r_a4.text = "Enterprise Vault Health Scorecard of 98% (A+ Grade) guaranteeing complete personal data sovereignty and DPDP Act statutory compliance.\n\n"
r_a4.font.size = Pt(11.5)
r_a4.font.color.rgb = TEXT_DARK

p_i3 = imp_tf.add_paragraph()
r_a5 = p_i3.add_run()
r_a5.text = "Production Deployability:\n"
r_a5.font.bold = True
r_a5.font.size = Pt(12)
r_a5.font.color.rgb = ROYAL_BLUE

r_a6 = p_i3.add_run()
r_a6.text = "138/138 automated unit and integration tests passing in 18.38 s across 24 modules with full scanner bridge and mobile camera capture support."
r_a6.font.size = Pt(11)
r_a6.font.color.rgb = RGBColor(71, 85, 105)

# 7. Bottom Banner: References
ref_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(1.2), Cm(37.6), Cm(57.0), Cm(3.2))
ref_card.fill.solid()
ref_card.fill.fore_color.rgb = WHITE
ref_card.line.color.rgb = RGBColor(191, 219, 254)
ref_card.line.width = Pt(1.5)

# Ref Tag
ref_tag = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(1.6), Cm(38.0), Cm(3.8), Cm(2.4))
ref_tag.fill.solid()
ref_tag.fill.fore_color.rgb = DARK_NAVY
ref_tag.line.fill.background()
rt_p = ref_tag.text_frame.paragraphs[0]
rt_p.text = "References"
rt_p.font.size = Pt(14)
rt_p.font.bold = True
rt_p.font.color.rgb = WHITE
rt_p.alignment = PP_ALIGN.CENTER

# References Text in 2 columns
ref_tx = slide.shapes.add_textbox(Cm(5.8), Cm(37.8), Cm(52.0), Cm(2.8))
rf_tf = ref_tx.text_frame
rf_tf.word_wrap = True
rf_tf.margin_left = rf_tf.margin_top = rf_tf.margin_right = rf_tf.margin_bottom = 0

rp1 = rf_tf.paragraphs[0]
rp1.text = "[1] A. R. Suryawanshi, 'Electronic document management system and method,' Indian Patent 489839, granted Dec. 27, 2023.     [2] R. Pandey, S. K. Singh, P. Sharma, 'Intelligent DMS using hybrid OCR & NLP,' in IEEE ICAC3, 2023."
rp1.font.size = Pt(11)
rp1.font.color.rgb = RGBColor(71, 85, 105)

rp2 = rf_tf.add_paragraph()
rp2.text = "[3] T. Lee et al., 'Integrating OCR and LLMs for enhanced document digitization in ERP,' in IEEE ICTC, 2024.     [4] O. H. Abdellatif et al., 'ERPA: Efficient RPA model integrating OCR & LLMs,' in IEEE MIUCC, 2024."
rp2.font.size = Pt(11)
rp2.font.color.rgb = RGBColor(71, 85, 105)

rp3 = rf_tf.add_paragraph()
rp3.text = "[5] D. Silva & C. Coutinho, 'Cloud-based documental management system: A bibliometric review,' in IEEE ISMSIT, 2024."
rp3.font.size = Pt(11)
rp3.font.color.rgb = RGBColor(71, 85, 105)

pptx_a2_path = OUTPUT_DIR / "DocVault_Capstone_Project_Poster_A2.pptx"
prs.save(str(pptx_a2_path))
print(f"Generated enriched A2 PowerPoint Poster at: {pptx_a2_path}")

# =========================================================================
# Render A2 PNG and PDF via Chrome Headless
# =========================================================================
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
HTML_URI = html_a2_path.resolve().as_uri()
PNG_A2_PATH = str((OUTPUT_DIR / "DocVault_Capstone_Project_Poster_A2.png").resolve())
PDF_A2_PATH = str((OUTPUT_DIR / "DocVault_Capstone_Project_Poster_A2.pdf").resolve())

print("Rendering high-res enriched A2 PNG (2800x1980)...")
subprocess.run([
    CHROME_PATH,
    "--headless=new",
    "--disable-gpu",
    "--no-sandbox",
    "--window-size=2800,1980",
    "--hide-scrollbars",
    f"--screenshot={PNG_A2_PATH}",
    HTML_URI
], check=True)
print(f"Rendered enriched A2 PNG: {PNG_A2_PATH}")

print("Rendering print-ready enriched A2 PDF...")
subprocess.run([
    CHROME_PATH,
    "--headless=new",
    "--disable-gpu",
    "--no-sandbox",
    "--print-to-pdf-no-header",
    f"--print-to-pdf={PDF_A2_PATH}",
    HTML_URI
], check=True)
print(f"Rendered enriched A2 PDF: {PDF_A2_PATH}")
