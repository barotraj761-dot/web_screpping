# %%writefile scraper.py
import sys
import time
import asyncio
import io
import pandas as pd
import streamlit as st
from playwright.async_api import async_playwright

# Windows par Playwright + Asyncio subprocess error fix karne ke liye
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

st.set_page_config(
    page_title="Dynamic AI Web Scraper",
    page_icon="🌐",
    layout="wide"
)

async def typewriter_log(logs: list, new_msg: str, placeholder, speed: float = 0.015):
    """AI-style character-by-character typing effect for live logs."""
    current = ""
    for ch in new_msg:
        current += ch
        rendered = "\n".join(f"- {line}" for line in logs + [current + " ▌"])
        placeholder.markdown(rendered)
        await asyncio.sleep(speed)
    logs.append(new_msg)
    placeholder.markdown("\n".join(f"- {line}" for line in logs))


async def smart_dynamic_scraper(url: str, scroll_count: int, log_placeholder):
    logs = []

    await typewriter_log(logs, "🚀 Initializing AI headless Chromium engine...", log_placeholder)
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--disable-http2", "--disable-blink-features=AutomationControlled"]
        )
        context = await browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"}
        )
        page = await context.new_page()

        await typewriter_log(logs, f"🌐 Connecting to {url} ...", log_placeholder)
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(2000)

        await typewriter_log(logs, "🧹 Cleaning ads, popups, and overlay clutter...", log_placeholder)
        await page.evaluate("""
            () => {
                const junkSelectors = [
                    'iframe', 'ins.adsbygoogle', '[id*="ad-"]', '[class*="ad-"]',
                    '[class*="ads"]', '[class*="popup"]', '[class*="cookie"]', '[class*="modal"]'
                ];
                junkSelectors.forEach(sel => {
                    document.querySelectorAll(sel).forEach(el => {
                        if (el.offsetHeight < 500) el.remove();
                    });
                });
            }
        """)

        for i in range(scroll_count):
            await typewriter_log(
                logs,
                f"📜 Scanning & scrolling dynamic feed ({i + 1}/{scroll_count})...",
                log_placeholder,
                speed=0.012
            )
            await page.evaluate("window.scrollBy(0, window.innerHeight)")
            await page.wait_for_timeout(1100)

        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(600)

        title = await page.title() or "Scraped Webpage"
        await typewriter_log(logs, "📸 Capturing clean HD webpage snapshot...", log_placeholder)
        img_bytes = await page.screenshot(full_page=True)

        await typewriter_log(logs, "🧠 Parsing DOM patterns & generating structured table...", log_placeholder)
        html_content = await page.content()

        # 1. HTML Tables extract karna
        tables_list = []
        try:
            raw_tables = pd.read_html(io.StringIO(html_content))
            for df in raw_tables:
                if not df.empty and len(df.columns) > 1:
                    tables_list.append(df.dropna(how="all"))
        except ValueError:
            pass

        # 2. Smart Auto-Pattern Detector
        items_list = await page.evaluate("""
            () => {
                const groups = {};
                const allEls = document.querySelectorAll('div, li, article, section, tr');

                allEls.forEach(el => {
                    if (['NAV', 'HEADER', 'FOOTER', 'SCRIPT', 'STYLE'].includes(el.tagName)) return;
                    const text = el.innerText ? el.innerText.trim() : "";
                    const lines = text.split('\\n').map(l => l.trim()).filter(Boolean);

                    if (lines.length >= 2 && lines.length <= 15 && text.length >= 20 && text.length <= 1000) {
                        const cls = (typeof el.className === 'string' && el.className.trim())
                            ? el.tagName + '.' + el.className.trim().split(/\\s+/).sort().join('.')
                            : el.tagName + '_parent_' + (el.parentElement ? el.parentElement.tagName : '');

                        if (!groups[cls]) groups[cls] = [];
                        groups[cls].push({ el, lines });
                    }
                });

                let bestGroup = [];
                for (const key in groups) {
                    if (groups[key].length > bestGroup.length && groups[key].length >= 3) {
                        bestGroup = groups[key];
                    }
                }

                if (bestGroup.length === 0) {
                    for (const key in groups) {
                        bestGroup = bestGroup.concat(groups[key]);
                    }
                }

                return bestGroup.slice(0, 200).map((item, idx) => {
                    const linkEl = item.el.querySelector('a');
                    return {
                        "Sr_No": idx + 1,
                        "Primary_Content": item.lines[0],
                        "Sub_Info_1": item.lines[1] || "",
                        "Sub_Info_2": item.lines.slice(2).join(' | '),
                        "Link": linkEl ? linkEl.href : ""
                    };
                });
            }
        """)

        await browser.close()
        await typewriter_log(logs, "✅ Extraction complete! Rendering structured output...", log_placeholder)
        return title, img_bytes, tables_list, items_list


def stream_dataframe(df: pd.DataFrame, height: int = 520):
    """AI generation ki tarah rows ko gradually stream karke table render karta hai."""
    status_line = st.empty()
    table_slot = st.empty()
    total = len(df)
    step = max(1, total // 12)  # ~12 smooth steps mein poori table generate hogi

    for end_idx in range(step, total + step, step):
        current_slice = df.iloc[: min(end_idx, total)]
        status_line.markdown(f"✨ *Generating rows: **{len(current_slice)} / {total}**...*")
        table_slot.dataframe(current_slice, width="stretch", height=height)
        time.sleep(0.08)

    status_line.markdown(f"**Extracted Structured Table (Total Rows: {total})**")


# --- Streamlit UI ---
st.title("🌐 Smart Dynamic Web Scraper")
st.caption("Rendered Ad-Free Preview + Automatic Table & Dynamic Pattern Extraction")

with st.sidebar:
    st.header("⚙️ Scraper Settings")
    url = st.text_input("Target Website URL", placeholder="https://quotes.toscrape.com/scroll")
    scroll_count = st.slider("Scroll Count (for lazy-loaded pages)", min_value=1, max_value=10, value=5)
    run_btn = st.button("🚀 Start Scraping", type="primary", width="stretch")

if "scrape_result" not in st.session_state:
    st.session_state.scrape_result = None
if "animate_once" not in st.session_state:
    st.session_state.animate_once = False

if run_btn:
    if not url.strip():
        st.warning("⚠️ Please enter a valid URL first.")
    else:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url.strip()

        with st.status("⏳ AI Scraper running...", expanded=True) as status_box:
            live_log = st.empty()
            try:
                title, img_bytes, tables_list, items_list = asyncio.run(
                    smart_dynamic_scraper(url, scroll_count, live_log)
                )
                st.session_state.scrape_result = {
                    "title": title,
                    "img_bytes": img_bytes,
                    "tables_list": tables_list,
                    "items_list": items_list,
                }
                st.session_state.animate_once = True
                status_box.update(label=f"✅ Completed: {title}", state="complete", expanded=False)
            except Exception as e:
                st.session_state.scrape_result = None
                status_box.update(label="❌ Scraping Failed", state="error")
                st.error(f"Error Details: {repr(e)}")

# 2 Separate Views (Page 1: Extracted Data | Page 2: Rendered Webpage)
if st.session_state.scrape_result:
    res = st.session_state.scrape_result
    should_animate = st.session_state.animate_once
    st.session_state.animate_once = False  # Tab switch ya download par repeat animation rokne ke liye

    tab1, tab2 = st.tabs(["📊 Extracted Dynamic Data", "🖥️ Rendered Webpage (Ad-Free)"])

    with tab1:
        st.subheader(f"📊 Extracted Dynamic Data — {res['title']}")
        if res["tables_list"]:
            for idx, df in enumerate(res["tables_list"]):
                st.markdown(f"**Table {idx + 1}**")
                if should_animate and idx == 0:
                    stream_dataframe(df, height=500)
                else:
                    st.markdown(f"*Rows: {len(df)}*")
                    st.dataframe(df, width="stretch", height=500)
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
            if should_animate:
                stream_dataframe(df_items, height=520)
            else:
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
        st.image(res["img_bytes"], caption=res["title"], width="stretch")
