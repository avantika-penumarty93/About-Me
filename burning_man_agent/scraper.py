"""
Burning Man camp scraper — year-agnostic.
Uses Playwright (headless Chromium) to bypass Cloudflare / JS rendering.

URL pattern auto-constructed from BURN_YEAR in config.py:
  https://burningman.org/black-rock-city/black-rock-city-{YEAR}/{YEAR}-camps/
"""

import asyncio
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup

import config


@dataclass
class Camp:
    name: str = ""
    profile_url: str = ""
    external_url: str = ""
    contact_email: str = ""
    description: str = ""
    location: str = ""
    camp_size: str = ""
    has_electricity: Optional[bool] = None
    has_shower: Optional[bool] = None
    has_shade: Optional[bool] = None
    has_tent_provided: Optional[bool] = None
    has_bed: Optional[bool] = None
    has_meals: Optional[bool] = None
    has_ac: Optional[bool] = None
    has_rv_hookup: Optional[bool] = None
    has_wifi: Optional[bool] = None
    has_storage: Optional[bool] = None
    has_shuttle: Optional[bool] = None
    has_bar: Optional[bool] = None
    dues_per_person: str = ""
    dues_for_two: str = ""
    work_shifts_required: Optional[bool] = None
    accepting_members: Optional[bool] = None
    spots_available: str = ""
    raw_profile_text: str = ""
    raw_website_text: str = ""
    amenity_score: int = 0
    budget_fit: str = ""
    no_work_fit: str = ""
    ai_summary: str = ""
    unanswered_questions: str = ""


EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")


def extract_emails(text: str) -> list[str]:
    return list(set(EMAIL_RE.findall(text)))


async def safe_goto(page: Page, url: str, timeout: int = 30_000) -> bool:
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
        return True
    except Exception:
        return False


async def get_html(page: Page) -> str:
    try:
        return await page.content()
    except Exception:
        return ""


def clean_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    return " ".join(soup.get_text(" ", strip=True).split())


class BurningManScraper:
    def __init__(self):
        self.camps: list[Camp] = []

    async def run(self, progress_cb=None) -> list[Camp]:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            ctx = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1280, "height": 900},
                locale="en-US",
            )
            page = await ctx.new_page()
            print(f"[scraper] Year: {config.BURN_YEAR}")
            print(f"[scraper] URL:  {config.CAMPS_URL}")
            await self._load_directory(page)
            total = min(len(self.camps), config.MAX_CAMPS)
            print(f"[scraper] Found {len(self.camps)} camps — enriching {total} ...")
            for i, camp in enumerate(self.camps[:total]):
                print(f"  [{i+1}/{total}] {camp.name}")
                await self._enrich_camp(page, camp)
                if progress_cb:
                    progress_cb(i + 1, total, camp.name)
                await asyncio.sleep(config.REQUEST_DELAY_SEC)
            await browser.close()
        return self.camps

    async def _load_directory(self, page: Page):
        ok = await safe_goto(page, config.CAMPS_URL, timeout=60_000)
        if not ok:
            await self._try_fallbacks(page)
            return
        loaded = False
        for sel in ["a[href*='camp']", ".camp", "[class*='camp']", "article", "ul li a"]:
            try:
                await page.wait_for_selector(sel, timeout=10_000)
                loaded = True
                break
            except Exception:
                continue
        if not loaded:
            await self._try_fallbacks(page)
            return
        for _ in range(10):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(1.5)
        self._parse_html(await get_html(page))
        while True:
            nxt = await page.query_selector("a[rel='next'], a:text('Next')")
            if not nxt:
                break
            try:
                await nxt.click()
                await page.wait_for_load_state("domcontentloaded")
                await asyncio.sleep(2)
                prev = len(self.camps)
                self._parse_html(await get_html(page))
                if len(self.camps) == prev:
                    break
            except Exception:
                break

    async def _try_fallbacks(self, page: Page):
        fallbacks = [config.CAMPS_URL, config.BM_YEAR_URL, "https://profiles.burningman.org/camps"]
        for url in fallbacks:
            if await safe_goto(page, url, timeout=30_000):
                self._parse_html(await get_html(page))
                if self.camps:
                    return
        print("[scraper] All URLs blocked — loading demo data for testing.")
        self._load_demo_camps()

    def _parse_html(self, html: str):
        soup = BeautifulSoup(html, "lxml")
        seen = set()
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith("#") or href.startswith("mailto:"):
                continue
            if href.startswith("/"):
                href = config.BM_BASE_URL + href
            elif not href.startswith("http"):
                continue
            name = a.get_text(strip=True)
            if not name or len(name) < 2 or len(name) > 120 or href in seen:
                continue
            if re.search(r"burningman\.org.*camp|profiles\.burningman\.org/camps?/", href, re.I):
                seen.add(href)
                self.camps.append(Camp(name=name, profile_url=href))
        if not self.camps:
            for tag in soup.find_all(["li", "tr", "div", "article"]):
                links = tag.find_all("a", href=True)
                if not links:
                    continue
                name = links[0].get_text(strip=True)
                if len(name) < 2 or len(name) > 120:
                    continue
                key = name.lower()
                if key in seen:
                    continue
                seen.add(key)
                ext = next((l["href"] for l in links if l["href"].startswith("http") and "burningman.org" not in l["href"]), "")
                self.camps.append(Camp(name=name, profile_url=links[0]["href"], external_url=ext))

    def _load_demo_camps(self):
        demos = [
            ("Entheon Village", "https://entheonvillage.com"),
            ("Camp Mystic", "https://campmystic.org"),
            ("Comfort & Joy", "https://www.comfortandjoy.org"),
            ("Pink Heart", "https://www.pinkheart.org"),
            ("Camp Soft Landing", ""),
        ]
        for name, url in demos:
            self.camps.append(Camp(name=name, external_url=url,
                profile_url=f"{config.BM_BASE_URL}/camps/{name.lower().replace(' ', '-')}"))

    async def _enrich_camp(self, page: Page, camp: Camp):
        if camp.profile_url:
            if await safe_goto(page, camp.profile_url):
                await asyncio.sleep(1)
                html = await get_html(page)
                text = clean_text(html)
                camp.raw_profile_text = text[:8000]
                emails = extract_emails(text)
                if emails:
                    camp.contact_email = emails[0]
                soup = BeautifulSoup(html, "lxml")
                for a in soup.find_all("a", href=True):
                    if a["href"].startswith("http") and "burningman.org" not in a["href"] and not camp.external_url:
                        camp.external_url = a["href"]
        if camp.external_url:
            if await safe_goto(page, camp.external_url):
                await asyncio.sleep(1)
                html = await get_html(page)
                text = clean_text(html)
                camp.raw_website_text = text[:8000]
                emails = extract_emails(text)
                if emails and not camp.contact_email:
                    camp.contact_email = emails[0]


def save_cache(camps: list[Camp]):
    Path(config.CACHE_FILE).write_text(json.dumps([asdict(c) for c in camps], indent=2))


def load_cache() -> list[Camp] | None:
    p = Path(config.CACHE_FILE)
    if not p.exists():
        return None
    raw = json.loads(p.read_text())
    return [Camp(**c) for c in raw]


def run_scraper(progress_cb=None) -> list[Camp]:
    return asyncio.run(BurningManScraper().run(progress_cb=progress_cb))
