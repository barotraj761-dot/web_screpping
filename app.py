import asyncio
import sys
from urllib.parse import urlparse
import pandas as pd
from playwright.async_api import async_playwright
import streamlit as st

if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

st.set_page_config(page_title="Dynamic Web Scraper", page_icon="⚡", layout="wide")
st.title("⚡ Dynamic Web Scraper (Live Row-by-Row)")

url_input = st.text_input("Dynamic Website URL daalein:", value="https://bbc.com")

col1, col2, col3 = st.columns([1, 1, 2])
with col1:
    headless_mode = st.checkbox("Headless mode", value=True)
with col2:
    scroll_steps = st.number_input("Scroll steps", min_value=1, max_value=15, value=6, step=1)
with col3:
    row_delay = st.slider(
        "Live print speed (har row ke beech delay - sec)",
        min_value=0.05,
        max_value=3.0,
        value=0.4,
        step=0.05,
    )


async def auto_scroll(page, steps: int, status_box):
    prev_height = 0
    for i in range(steps):
        status_box.info(f"📜 Dynamic content load ho raha hai... Scroll {i + 1}/{steps}")
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(1200)
        try:
            await page.wait_for_load_state("networkidle", timeout=4000)
        except Exception:
            pass
        new_height = await page.evaluate("document.body.scrollHeight")
        if new_height == prev_height and i >= 2:
            break
        prev_height = new_height


async def scrape_dynamic_site(
    target_url: str,
    headless: bool,
    steps: int,
    delay: float,
    status_box,
    live_table_box,
):
    target_url = target_url.strip()
    if not target_url.startswith(("http://", "https://")):
        target_url = "https://" + target_url

    playwright = await async_playwright().start()
    browser = None
    try:
        status_box.info("🌐 Browser launch ho raha hai...")
        browser = await playwright.chromium.launch(
            headless=headless,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 900},
        )
        page = await context.new_page()

        blocked_hosts = (
            "doubleclick.net",
            "googlesyndication.com",
            "googleadservices.com",
            "adservice.google.com",
        )

        async def handle_route(route):
            host = urlparse(route.request.url).netloc.lower()
            if any(b in host for b in blocked_hosts):
                await route.abort()
            else:
                await route.continue_()

        await page.route("**/*", handle_route)

        status_box.info(f"⏳ Dynamic page load ho raha hai: {target_url}")
        try:
            await page.goto(target_url, wait_until="networkidle", timeout=35000)
        except Exception:
            # Heavy live-streaming/analytics sites networkidle tak nahi rukti
            await page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
            await page.wait_for_timeout(2500)

        # Cookie / Pop-up dismissal
        for btn_text in ["Accept", "Accept all", "Agree", "Close", "Skip", "No thanks", "Got it"]:
            try:
                btn = page.get_by_role("button", name=btn_text).first
                if await btn.is_visible(timeout=800):
                    await btn.click(timeout=1500)
            except Exception:
                pass

        await auto_scroll(page, steps, status_box)

        title = await page.title()
        status_box.success(f"✅ Page Title: {title} — Ab data ek-ek karke extract ho raha hai...")

        # 1. HTML tables check
        tables_count = await page.locator("table").count()
        if tables_count > 0:
            html = await page.content()
            all_tables = [df for df in pd.read_html(html) if len(df) > 1]
            if all_tables:
                return title, "tables", all_tables

        # 2. Headings + ARIA headings + Article/Card fallback
        selector = (
            "main h1, main h2, main h3, [role='heading'], "
            "article h2, article h3, h1, h2, h3"
        )
        items = await page.locator(selector).all()
        rows, seen = [], set()

        for el in items:
            try:
                if not await el.is_visible():
                    continue
                text = " ".join((await el.inner_text()).split())
                if len(text) > 10 and text not in seen:
                    seen.add(text)
                    tag = await el.evaluate(
                        """e => (e.getAttribute('role') || e.tagName).toLowerCase()"""
                    )
                    href = await el.evaluate(
                        """e => {
                            const a = e.querySelector('a') || e.closest('a');
                            return a ? a.href : '';
                        }"""
                    )
                    rows.append({
                        "Sr_No": len(rows) + 1,
                        "Tag": tag.upper(),
                        "Scraped_Text": text,
                        "Link": href,
                    })

                    status_box.info(f"📥 Item #{len(rows)} scraped: {text[:80]}...")
                    live_table_box.dataframe(pd.DataFrame(rows), use_container_width=True)
                    await asyncio.sleep(delay)
            except Exception:
                continue

        # Fallback: agar headings kam/zero milein toh visible cards/articles nikaalo
        if len(rows) < 3:
            cards = await page.locator("article, [class*='card'], [class*='Card']").all()
            for card in cards:
                try:
                    if not await card.is_visible():
                        continue
                    lines = [
                        line.strip()
                        for line in (await card.inner_text()).splitlines()
                        if len(line.strip()) > 12
                    ]
                    if not lines:
                        continue
                    headline = lines[0]
                    if headline in seen:
                        continue
                    seen.add(headline)
                    href = await card.evaluate(
                        """e => {
                            const a = e.querySelector('a[href]');
                            return a ? a.href : '';
                        }"""
                    )
                    rows.append({
                        "Sr_No": len(rows) + 1,
                        "Tag": "CARD",
                        "Scraped_Text": headline,
                        "Link": href,
                    })
                    status_box.info(f"📥 Card #{len(rows)} scraped: {headline[:80]}...")
                    live_table_box.dataframe(pd.DataFrame(rows), use_container_width=True)
                    await asyncio.sleep(delay)
                except Exception:
                    continue

        return title, "dynamic_items", [pd.DataFrame(rows)]

    finally:
        if browser:
            await browser.close()
        await playwright.stop()


if st.button("🚀 Start Dynamic Scraping", type="primary"):
    if not url_input.strip():
        st.warning("Pehle koi valid URL daalein.")
    else:
        status_placeholder = st.empty()
        table_placeholder = st.empty()
        try:
            page_title, data_type, dfs = asyncio.run(
                scrape_dynamic_site(
                    url_input,
                    headless_mode,
                    int(scroll_steps),
                    row_delay,
                    status_placeholder,
                    table_placeholder,
                )
            )
            status_placeholder.success(f"🎉 Complete! Page Title: {page_title}")

            table_placeholder.empty()
            for idx, df in enumerate(dfs):
                st.subheader(f"📊 Final Table {idx + 1} ({len(df)} rows)")
                st.dataframe(df, use_container_width=True)
                csv = df.to_csv(index=False).encode("utf-8")
                st.download_button(
                    label=f"⬇️ Download Table {idx + 1} CSV",
                    data=csv,
                    file_name=f"dynamic_scraped_{idx + 1}.csv",
                    mime="text/csv",
                    key=f"dl_{idx}",
                )
        except Exception as e:
            status_placeholder.error(f"❌ Error aaya: {e}")
