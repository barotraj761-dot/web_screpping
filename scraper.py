# %%writefile scraper.py
import sys
import asyncio
import re
import traceback
from io import StringIO
import pandas as pd
import requests
from bs4 import BeautifulSoup
import streamlit as st
from playwright.async_api import async_playwright

# Windows par Playwright + Streamlit asyncio fix
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

st.set_page_config(page_title="Dynamic AI Web Scraper", page_icon="🌐", layout="wide")


# ---------------------------------------------------------
# 1. STATIC SCRAPER (Requests + BeautifulSoup + read_html)
# ---------------------------------------------------------
def static_fallback_scraper(url: str):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    html = resp.text
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.string.strip() if soup.title and soup.title.string else url

    try:
        tables_list = pd.read_html(StringIO(html))
    except ValueError:
        tables_list = []

    items_list = extract_dynamic_items(soup)
    return title, None, tables_list, items_list


# ---------------------------------------------------------
# 2. SMART PATTERN & CARD EXTRACTOR
# ---------------------------------------------------------
def extract_dynamic_items(soup: BeautifulSoup):
    for tag in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
        tag.decompose()

    items = []
    seen = set()

    candidates = soup.find_all(["div", "li", "article", "tr"], limit=2500)
    for el in candidates:
        if el.find(["div", "article"]) and len(el.find_all(["div", "article"])) > 6:
            continue

        lines = [line.strip() for line in el.get_text("\n", strip=True).split("\n") if line.strip()]
        if 2 <= len(lines) <= 10:
            primary = lines[0]
            if len(primary) < 4 or primary in seen:
                continue
            seen.add(primary)

            price_match = next((l for l in lines if re.search(r"(₹|\$|€|£|Rs\.?)\s?[\d,]+", l)), "")
            rating_match = next((l for l in lines if re.search(r"\b[1-5]\.\d\b", l)), "")
            sub_1 = price_match if price_match else (lines[1] if len(lines) > 1 else "")
            sub_2 = rating_match if rating_match else (" | ".join(lines[2:5]) if len(lines) > 2 else "")

            link_tag = el.find("a", href=True)
            link = link_tag["href"] if link_tag else ""

            items.append({
                "Primary_Content": primary[:200],
                "Sub_Info_1": sub_1[:150],
                "Sub_Info_2": sub_2[:250],
                "Link": link,
            })

    return items


# ---------------------------------------------------------
# 3. SMART DYNAMIC SCRAPER (Playwright + Anti-Timeout Fix)
# ---------------------------------------------------------
async def smart_dynamic_scraper(url: str, scroll_count: int, live_log):
    logs = []

    def log(msg):
        logs.append(f"- {msg}")
        live_log.markdown("\n".join(logs))

    log("🚀 Initializing AI headless Chromium engine...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = await browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()

        log(f"🌐 Connecting to {url} ...")
        await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(2000)

        log("🧹 Cleaning ads, popups, and overlay clutter...")
        await page.evaluate("""
            () => {
                const selectors = [
                    '[class*="popup"]', '[class*="modal"]', '[class*="cookie"]',
                    '[class*="banner"]', '[id*="popup"]', '[id*="modal"]',
                    'iframe[src*="ads"]', '[class*="overlay"]'
                ];
                selectors.forEach(sel => {
                    document.querySelectorAll(sel).forEach(el => {
                        if (el.innerText.length < 400) el.remove();
                    });
                });
            }
        """)

        for i in range(1, scroll_count + 1):
            log(f"📜 Scanning & scrolling dynamic feed ({i}/{scroll_count})...")
            await page.evaluate("window.scrollBy(0, window.innerHeight * 1.2)")
            await page.wait_for_timeout(1200)

        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(500)

        log("📸 Capturing clean HD webpage snapshot...")
        try:
            img_bytes = await page.screenshot(
                full_page=False,
                animations="disabled",
                timeout=15000,
            )
        except Exception:
            img_bytes = None
            log("⚠️ Snapshot skipped (heavy page animations), continuing data extraction...")

        title = await page.title()
        html = await page.content()
        await browser.close()

    try:
        tables_list = pd.read_html(StringIO(html))
    except ValueError:
        tables_list = []

    soup = BeautifulSoup(html, "lxml")
    items_list = extract_dynamic_items(soup)

    return title, img_bytes, tables_list, items_list


# ---------------------------------------------------------
# 4. STREAMLIT UI & SESSION STATE
# ---------------------------------------------------------
if "scrape_result" not in st.session_state:
    st.session_state.scrape_result = None

with st.sidebar:
    st.header("⚙️ Scraper Settings")
    url_input = st.text_input(
        "Target Website URL",
        value="https://quotes.toscrape.com/js/",
    )
    scroll_count = st.slider("Scroll Count (for lazy-loaded pages)", 1, 10, 3)
    mode = st.radio(
        "Scraping Mode",
        ["Dynamic Only (Playwright)", "Auto (Dynamic + Static Fallback)", "Static Only (Fast)"],
    )
    start_btn = st.button("🚀 Start Scraping", type="primary", width="stretch")

st.title("🌐 Smart Dynamic Web Scraper")
st.caption("Rendered Ad-Free Preview + Automatic Table & Dynamic Pattern Extraction")

if start_btn and url_input.strip():
    url = url_input.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    with st.status("⏳ AI Scraper running...", expanded=True) as status_box:
        live_log = st.empty()
        try:
            if mode == "Static Only (Fast)":
                live_log.markdown("- ⚡ Running fast static HTML scraper...")
                title, img_bytes, tables_list, items_list = static_fallback_scraper(url)
            else:
                try:
                    title, img_bytes, tables_list, items_list = asyncio.run(
                        smart_dynamic_scraper(url, scroll_count, live_log)
                    )
                except Exception as dyn_err:
                    if mode == "Auto (Dynamic + Static Fallback)":
                        live_log.markdown(
                            f"- ⚠️ Dynamic mode issue (`{type(dyn_err).__name__}`), switching to Static Fallback..."
                        )
                        title, img_bytes, tables_list, items_list = static_fallback_scraper(url)
                    else:
                        raise dyn_err

            st.session_state.scrape_result = {
                "title": title,
                "img_bytes": img_bytes,
                "tables_list": tables_list,
                "items_list": items_list,
            }
            status_box.update(label=f"✅ Completed: {title}", state="complete", expanded=False)

        except Exception as e:
            st.session_state.scrape_result = None
            status_box.update(label="❌ Scraping Failed", state="error")
            st.error(f"Error Details: {repr(e)}")
            st.code(traceback.format_exc(), language="python")

if st.session_state.scrape_result:
    res = st.session_state.scrape_result
    tab1, tab2 = st.tabs(["📊 Extracted Dynamic Data", "🖥️ Rendered Webpage (Ad-Free)"])

    with tab1:
        st.subheader(f"📊 Extracted Dynamic Data — {res['title']}")
        if res["tables_list"]:
            for idx, df in enumerate(res["tables_list"]):
                st.markdown(f"**Table {idx + 1}** *(Rows: {len(df)})*")
                st.dataframe(df, width="stretch", height=450)
                st.download_button(
                    f"⬇️ Download Table {idx + 1} (CSV)",
                    df.to_csv(index=False).encode("utf-8"),
                    file_name=f"table_{idx + 1}.csv",
                    mime="text/csv",
                    key=f"t_{idx}",
                )
        elif res["items_list"]:
            df_items = pd.DataFrame(res["items_list"]).drop_duplicates(
                subset=["Primary_Content", "Sub_Info_1"]
            )
            st.markdown(f"**Extracted Structured Table (Total Rows: {len(df_items)})**")
            st.dataframe(df_items, width="stretch", height=520)
            st.download_button(
                "⬇️ Download Scraped Table (CSV)",
                df_items.to_csv(index=False).encode("utf-8"),
                file_name="dynamic_scraped_data.csv",
                mime="text/csv",
                key="download_items",
            )
        else:
            st.warning("Is page par koi structured data nahi mila. Scroll count badha kar try karein.")

    with tab2:
        st.subheader(f"🖥️ Rendered Webpage (Ad-Free) — {res['title']}")
        if res["img_bytes"]:
            st.image(res["img_bytes"], caption=res["title"], width="stretch")
        else:
            st.info("Snapshot available nahi hai, lekin Tab 1 me data extract ho gaya hai.")
