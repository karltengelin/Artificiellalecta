"""Daglig bevakning och versionsbundna analysuppdrag i kapitalets förhandsmiljö."""

from __future__ import annotations

import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from pydantic import Field
from sqlalchemy import JSON, Column, DateTime, MetaData, String, Table, insert, select, text, update

from capital import active_orders
from capital.gateway import STOCKHOLM
from capital.sources import Record
from services.errors import ConflictError, NotFoundError
from utils.checksums import canonical_hash

NEWS_TOOL = "search_capital_news"
ORDER_TOOL = "read_capital_order"
PREVIEW_TOOL = "preview_capital_order"
MAX_FEED_BYTES = 1_000_000
NEWS_DAYS = 7
MAX_HOLDINGS_REPORT_AGE = 90
MAX_ITEMS = 72
ANALYSIS_CLAIM_TIMEOUT = timedelta(minutes=5)
METADATA = MetaData()
RESEARCH = Table(
    "capital_research", METADATA,
    Column("id", String(80), primary_key=True),
    Column("kind", String(16), nullable=False, index=True),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    Column("body", JSON, nullable=False),
)


@dataclass(frozen=True)
class Feed:
    title: str
    url: str
    kind: str
    link_hosts: tuple[str, ...]


FEEDS = (
    Feed("Nasdaq Nordic", "https://api.news.eu.nasdaq.com/news/rss/nasdaqNordicNews", "company",
         ("view.news.eu.nasdaq.com", "www.nasdaq.com", "www.nasdaqomxnordic.com")),
    Feed("Sveriges riksbank", "https://www.riksbank.se/sv/rss/pressmeddelanden/", "macro", ("www.riksbank.se",)),
    Feed("ECB", "https://www.ecb.europa.eu/rss/press.html", "macro", ("www.ecb.europa.eu",)),
)
COMPANY = re.compile(
    r"\bwelcomes\s+(?P<listing>.+?)\s+to\s+(?:the\s+)?(?:Nasdaq|Main Market)"
    r"|^(?P<issuer>[^:]{3,75}?\b(?:AB|ASA|A/S|Oyj|Plc|Inc\.?|Corporation))\s*:",
    re.IGNORECASE,
)
VARIANTS = {
    "SE0017486897": ("Atlas Copco",),
    "SE0017486889": ("Atlas Copco",),
    "SE0000115446": ("AB Volvo", "Volvo Group", "Volvokoncernen", "Volvo B"),
    "SE0000872095": ("Sobi", "Swedish Orphan Biovitrum"),
    "SE0000148884": ("SEB", "Skandinaviska Enskilda Banken"),
}


class NewsQuery(Record):
    query: str = Field(default="", max_length=180, description="Sökord, bolagsnamn eller börskod i de publika nyhetsflödena.")


class OrderEstimate(Record):
    instrument: str = Field(pattern=r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$", description="En av portföljens handlingsbara aktieserier, som ISIN.")
    side: str = Field(pattern=r"^(buy|sell)$")
    quantity: int = Field(ge=1, le=1_000_000)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _download(url):
    opener = build_opener(NoRedirect())
    with opener.open(Request(url, headers={"User-Agent": "Certa capital research (RSS)",
                                          "Accept": "application/rss+xml, application/xml, text/xml"}), timeout=5) as response:
        return response.read(MAX_FEED_BYTES + 1)


def _published(raw):
    try:
        try:
            result = parsedate_to_datetime(raw)
        except (ValueError, TypeError):
            result = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return result.astimezone(UTC) if result.tzinfo else None
    except (ValueError, TypeError, AttributeError, OverflowError):
        return None


def _trusted_link(link, feed):
    try:
        parts = urlsplit(link)
        return (parts.scheme == "https" and parts.hostname in feed.link_hosts
                and not (parts.username or parts.password) and parts.port in (None, 443))
    except ValueError:
        return False


def feed_items(feed, raw, now):
    if (len(raw) > MAX_FEED_BYTES or re.search(br"<!\s*(DOCTYPE|ENTITY)", raw, re.IGNORECASE)
            or b"\x00" in raw):
        raise ValueError("Ogiltigt RSS-flöde.")
    channel = ET.fromstring(raw).find("channel")
    if channel is None:
        raise ValueError("RSS-kanal saknas.")
    for item in channel.findall("item")[:MAX_ITEMS]:
        title = " ".join((item.findtext("title") or "").split())[:220]
        link = (item.findtext("link") or "").strip()
        published = _published(item.findtext("pubDate"))
        if not title or not published or not now - timedelta(days=NEWS_DAYS) <= published <= now:
            continue
        if not _trusted_link(link, feed) or len(link) > 1024:
            continue
        match = COMPANY.search(title) if feed.kind == "company" else None
        issuer = (match["listing"] or match["issuer"]).strip()[:100] if match else None
        yield {
            "id": canonical_hash({"url": link.split("#", 1)[0]}),
            "title": title, "url": link, "source": feed.title, "published": published.isoformat(),
            "kind": feed.kind, "issuer": issuer,
        }


def collect(now, *, fetch=_download):
    news, coverage = {}, []
    for feed in FEEDS:
        try:
            items = tuple(feed_items(feed, fetch(feed.url), now))
        except (OSError, URLError, ET.ParseError, ValueError):
            coverage.append({"source": feed.title, "status": "unavailable", "items": 0})
            continue
        coverage.append({"source": feed.title, "status": "checked", "items": len(items)})
        news.update({row["id"]: row for row in items})
    return sorted(news.values(), key=lambda row: row["published"], reverse=True)[:MAX_ITEMS], coverage


def _words(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


def _contains(phrase, title):
    return f" {_words(phrase)} " in f" {_words(title)} "


def _universe(state):
    model = state["opening"].model
    quantities = state["positions"].quantities
    held = {item.isin for item in model.instruments if quantities[item.isin] > 0}
    universe = {item.isin: {"name": item.name, "kind": "fund", "held": item.isin in held,
                           "aliases": (item.name,)} for item in model.funds}
    for item in model.companies:
        universe[item.isin] = {"name": item.name, "kind": "stock", "held": item.isin in held,
                               "aliases": VARIANTS.get(item.isin, (item.name,))}
    return universe


def build_scan(state, news, coverage, now):
    universe = _universe(state)
    portfolio, market, candidates, seen = [], [], [], set()
    day = now.astimezone(STOCKHOLM).date()
    fund_reports = {}
    for exposure in state["opening"].model.exposures:
        if exposure.verified_on <= day:
            fund_reports[exposure.fund_isin] = max(fund_reports.get(exposure.fund_isin, date.min), exposure.as_of)
    for isin, entry in universe.items():
        if entry["kind"] == "fund":
            date_of_report = fund_reports.get(isin)
            entry["report_date"] = date_of_report.isoformat() if date_of_report else None
            entry["report_stale"] = date_of_report is not None and (day - date_of_report).days > MAX_HOLDINGS_REPORT_AGE
    for row in news:
        names = [entry["name"] for entry in universe.values()
                 if any(_contains(alias, row["title"]) for alias in entry["aliases"])]
        signals = []
        if row["kind"] == "macro" and any(_contains(token, row["title"]) for token in (
            "styrränta", "penningpolitik", "penningpolitiskt", "monetary policy", "interest rates", "inflation",
        )):
            signals = [item.name for item in state["opening"].model.funds
                       if item.bucket == "sek_fixed_income" and universe[item.isin]["held"]]
        finding = row | {"related": names, "potential": signals}
        if names:
            portfolio.append(finding)
        else:
            market.append(finding)
        issuer = row.get("issuer")
        if issuer and not names and _words(issuer) not in seen and len(candidates) < 8:
            seen.add(_words(issuer))
            candidates.append(finding | {"question": (
                f"Vad betyder händelsen för {issuer}s intjäning, värdering och portföljpassform, "
                "och vilka källor skulle kunna motbevisa investeringsidén?"
            )})
    return {
        "date": day.isoformat(),
        "coverage": coverage, "universe": [{key: value for key, value in entry.items() if key != "aliases"}
                                           for entry in universe.values()],
        "portfolio": portfolio, "market": market, "candidates": candidates,
    }


def lookup(news, query):
    words = _words(query).split()
    if not words:
        return list(news)[:12]
    hits = []
    for item in news:
        haystack = set(_words(" ".join((item["title"], item["source"], item.get("issuer") or ""))).split())
        score = sum(word in haystack for word in words)
        if score:
            hits.append((score, item))
    hits.sort(key=lambda hit: (hit[0], hit[1]["published"]), reverse=True)
    return [item for _, item in hits[:12]]


def install(session):
    METADATA.create_all(session.connection())


def _serialize(session, key):
    if session.get_bind().dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": key})


def latest(session):
    return session.scalar(select(RESEARCH.c.body).where(RESEARCH.c.kind == "scan").order_by(RESEARCH.c.id.desc()).limit(1))


def daily_scan(session, state, now, *, fetch=_download):
    key = "scan:" + now.astimezone(STOCKHOLM).date().isoformat()
    _serialize(session, key)
    previous = session.scalar(select(RESEARCH.c.body).where(RESEARCH.c.id == key))
    if previous is not None and all(row["status"] == "checked" for row in previous["coverage"]):
        return previous
    news, coverage = collect(now, fetch=fetch)
    report = build_scan(state, news, coverage, now)
    if previous is not None:
        # Behåll redan inlästa källhändelser vid omprov samma dag så länge de kan beläggas.
        merged = {row["id"]: row for row in (*previous["portfolio"], *previous["market"], *news)}
        report = build_scan(state, sorted(merged.values(), key=lambda row: row["published"], reverse=True)[:MAX_ITEMS],
                            coverage, now)
        session.execute(update(RESEARCH).where(RESEARCH.c.id == key).values(body=report, recorded_at=now))
    else:
        session.execute(insert(RESEARCH).values(id=key, kind="scan", body=report, recorded_at=now))
    return report


def analyses(session):
    return tuple(session.scalars(select(RESEARCH.c.body).where(RESEARCH.c.kind == "analysis")
                                .order_by(RESEARCH.c.recorded_at.desc()).limit(25)))


def request_analysis(session, evidence_id, actor, now):
    report = latest(session)
    candidate = next((row for row in (report or {}).get("candidates", []) if row["id"] == evidence_id), None)
    if candidate is None:
        raise NotFoundError("Fyndet finns inte bland dagens förslag.")
    key = "analysis:" + evidence_id
    _serialize(session, key)
    item = session.scalar(select(RESEARCH.c.body).where(RESEARCH.c.id == key))
    if item is not None:
        return item
    item = {"id": evidence_id, "subject": candidate["issuer"], "question": candidate["question"],
            "basis": candidate, "status": "requested", "actor": actor, "requested_at": now.isoformat()}
    session.execute(insert(RESEARCH).values(id=key, kind="analysis", recorded_at=now, body=item))
    return item


def _claim_in_progress(item, now):
    return (item["status"] == "running"
            and datetime.fromisoformat(item["started_at"]) > now - ANALYSIS_CLAIM_TIMEOUT)


def analysis_error(item, now):
    if item["status"] == "requested" and item.get("last_error"):
        return item["last_error"].removesuffix(" Försök igen.")
    if item["status"] == "running" and not _claim_in_progress(item, now):
        return "Analysen avbröts innan ett svar sparades."
    return None


def claim_analysis(session, evidence_id, now):
    key = "analysis:" + evidence_id
    item = session.scalar(select(RESEARCH.c.body).where(RESEARCH.c.id == key).with_for_update())
    if item is None:
        raise NotFoundError("Analysuppdraget finns inte.")
    if item["status"] == "completed" or _claim_in_progress(item, now):
        return None
    item |= {"status": "running", "started_at": now.isoformat()}
    session.execute(update(RESEARCH).where(RESEARCH.c.id == key).values(body=item))
    return item


def complete_analysis(session, claim, message, now):
    key = "analysis:" + claim["id"]
    item = session.scalar(select(RESEARCH.c.body).where(RESEARCH.c.id == key).with_for_update())
    if item is None or item["status"] != "running" or item["started_at"] != claim["started_at"]:
        raise ConflictError("Analysuppdraget har redan hanterats.")
    result = (item | {"status": "completed", "result": message, "completed_at": now.isoformat()} if message
              else item | {"status": "requested", "last_error": "Analysen kunde inte slutföras."})
    session.execute(update(RESEARCH).where(RESEARCH.c.id == key).values(body=result))
    return result
