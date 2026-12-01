"""
DocVault App Icon Suite Generator
Generates high-resolution vector and raster icons (SVG, 1024x1024 PNG, 512x512 PNG, 192x192 PNG, Windows ICO)
for Desktop Flutter, Mobile PWA, Web Companion, and Chrome Extension.
"""

from pathlib import Path
import fitz
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = ROOT_DIR / "data" / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)

FLUTTER_ASSETS_DIR = ROOT_DIR / "frontend_flutter" / "assets"
FLUTTER_WINDOWS_RES = ROOT_DIR / "frontend_flutter" / "windows" / "runner" / "resources"
CHROME_EXT_DIR = ROOT_DIR / "chrome_extension"

SVG_ICON = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <radialGradient id="bgGlow" cx="50%" cy="35%" r="65%">
      <stop offset="0%" stop-color="#14365d"/>
      <stop offset="55%" stop-color="#09182b"/>
      <stop offset="100%" stop-color="#040a13"/>
    </radialGradient>
    <linearGradient id="shieldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="40%" stop-color="#0284c7"/>
      <stop offset="100%" stop-color="#1e40af"/>
    </linearGradient>
    <linearGradient id="accentGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#34d399"/>
      <stop offset="100%" stop-color="#059669"/>
    </linearGradient>
    <linearGradient id="borderGlow" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.9"/>
      <stop offset="50%" stop-color="#0284c7" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="#10b981" stop-opacity="0.7"/>
    </linearGradient>
    <linearGradient id="docGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#f1f5f9"/>
    </linearGradient>
    <filter id="softGlow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="12" result="blur"/>
      <feComposite in="SourceGraphic" in2="blur" operator="over"/>
    </filter>
  </defs>

  <!-- App Squircle Base (Modern Apple/Android rounded container) -->
  <rect x="18" y="18" width="476" height="476" rx="112" fill="url(#bgGlow)" stroke="url(#borderGlow)" stroke-width="7"/>

  <!-- Patent Calibration Geometry (Visualizing Claim 1-3 Dimension Matching) -->
  <circle cx="256" cy="256" r="198" fill="none" stroke="#38bdf8" stroke-width="1.8" stroke-opacity="0.22" stroke-dasharray="10 8"/>
  <circle cx="256" cy="256" r="228" fill="none" stroke="#10b981" stroke-width="1.4" stroke-opacity="0.18"/>

  <!-- Outer Cyber Shield (Enterprise Vault Security) -->
  <path d="M256 64 L396 122 C396 266 338 378 256 434 C174 378 116 266 116 122 Z" 
        fill="url(#shieldGrad)" filter="url(#softGlow)"/>

  <!-- Inner Dark Core for Dimensional Contrast -->
  <path d="M256 90 L372 138 C372 254 324 348 256 396 C188 348 140 254 140 138 Z" 
        fill="#071322" stroke="#38bdf8" stroke-width="2.5" stroke-opacity="0.5"/>

  <!-- Document Silhouette with Precision Folded Corner -->
  <path d="M204 152 L280 152 L320 192 L320 326 C320 334 314 340 306 340 L204 340 C196 340 190 334 190 326 L190 166 C190 158 196 152 204 152 Z" 
        fill="url(#docGrad)"/>
  <!-- Folded Corner Geometry -->
  <path d="M280 152 L280 192 L320 192 Z" fill="#94a3b8"/>

  <!-- Document Classification Bands (Patent Claims 1-3) -->
  <rect x="212" y="218" width="84" height="8" rx="4" fill="#0284c7"/>
  <rect x="212" y="240" width="84" height="7" rx="3.5" fill="#64748b"/>
  <rect x="212" y="260" width="58" height="7" rx="3.5" fill="#94a3b8"/>

  <!-- Security Verification Emerald Badge (UIDAI Redaction & HMAC-SHA256 Authenticity) -->
  <circle cx="256" cy="360" r="48" fill="url(#accentGrad)" stroke="#ffffff" stroke-width="5"/>
  <!-- Verified Crisp Checkmark -->
  <path d="M239 360 L251 372 L274 349" fill="none" stroke="#ffffff" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
'''


def generate_all_icons():
    # 1. Save Master SVG
    svg_path = STATIC_DIR / "icon.svg"
    svg_path.write_text(SVG_ICON, encoding="utf-8")
    print(f"[OK] Master SVG: {svg_path}")

    # 2. Render 1024x1024 via PyMuPDF
    doc = fitz.open(stream=SVG_ICON.encode("utf-8"), filetype="svg")
    page = doc[0]

    pix1024 = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0))
    p1024 = STATIC_DIR / "icon-1024.png"
    p1024.write_bytes(pix1024.tobytes("png"))

    # Update Flutter Desktop assets
    if FLUTTER_ASSETS_DIR.exists():
        flutter_icon = FLUTTER_ASSETS_DIR / "docvault_icon.png"
        flutter_icon.write_bytes(pix1024.tobytes("png"))
        print(f"[OK] Flutter Desktop Icon: {flutter_icon} (1024x1024)")

    # 3. 512x512
    pix512 = page.get_pixmap(matrix=fitz.Matrix(1.0, 1.0))
    p512 = STATIC_DIR / "icon-512.png"
    p512.write_bytes(pix512.tobytes("png"))
    print(f"[OK] PWA Icon 512: {p512}")

    # 4. 192x192
    pix192 = page.get_pixmap(matrix=fitz.Matrix(192 / 512, 192 / 512))
    p192 = STATIC_DIR / "icon-192.png"
    p192.write_bytes(pix192.tobytes("png"))
    print(f"[OK] PWA Icon 192: {p192}")

    # 5. Favicon & Chrome Extension Icons
    pix128 = page.get_pixmap(matrix=fitz.Matrix(128 / 512, 128 / 512))
    pix48 = page.get_pixmap(matrix=fitz.Matrix(48 / 512, 48 / 512))
    pix16 = page.get_pixmap(matrix=fitz.Matrix(16 / 512, 16 / 512))

    (STATIC_DIR / "favicon.png").write_bytes(pix48.tobytes("png"))

    if CHROME_EXT_DIR.exists():
        (CHROME_EXT_DIR / "icon-128.png").write_bytes(pix128.tobytes("png"))
        (CHROME_EXT_DIR / "icon-48.png").write_bytes(pix48.tobytes("png"))
        (CHROME_EXT_DIR / "icon-16.png").write_bytes(pix16.tobytes("png"))
        print(f"[OK] Chrome Extension Icons: 16px, 48px, 128px")

    # 6. Windows .ICO file for native Windows executable
    im1024 = Image.open(p1024)
    ico_path = STATIC_DIR / "favicon.ico"
    im1024.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"[OK] Windows/Web Favicon ICO: {ico_path}")

    if FLUTTER_WINDOWS_RES.exists():
        win_ico = FLUTTER_WINDOWS_RES / "app_icon.ico"
        im1024.save(win_ico, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        print(f"[OK] Flutter Windows App Icon: {win_ico}")

    doc.close()
    print("\nComplete icon suite generated across Desktop, Mobile, and Web!")


if __name__ == "__main__":
    generate_all_icons()
