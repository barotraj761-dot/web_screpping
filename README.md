%%writefile README.md
# 🌐 Smart Dynamic Web Scraper

An interactive AI-styled dynamic web scraping application built with **Streamlit**, **Playwright**, and **Pandas**.

## ✨ Key Features
- **Dynamic JavaScript Rendering:** Uses headless Chromium (`Playwright`) with automated lazy-load scrolling.
- **Ad & Popup Removal:** Strips cookie modals, overlays, and ad banners before capturing an HD full-page preview.
- **Auto-Pattern & Table Extraction:** Automatically extracts HTML `<table>` elements or detects repeating DOM patterns into structured tables.
- **Dual-Tab Workspace:** Clean separation between **Extracted Dynamic Data** (with instant CSV export) and **Rendered Webpage Preview**.

## 🛠️ Tech Stack
- **Frontend:** Streamlit
- **Browser Automation:** Playwright (Async Chromium)
- **Data Processing:** Pandas, lxml

## 🚀 Run Locally
```bash
pip install -r requirements.txt
playwright install chromium
streamlit run scraper.py
