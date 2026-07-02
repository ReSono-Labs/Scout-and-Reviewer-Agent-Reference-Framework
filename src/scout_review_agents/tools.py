from __future__ import annotations

from html.parser import HTMLParser
from time import monotonic
from typing import Any
from urllib.parse import urljoin, urlparse
import re

import httpx

from .persistence import RunStore


URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)


class ToolBudget:
    def __init__(self, budgets: dict[str, int]) -> None:
        self.budgets = budgets
        self.counts: dict[str, int] = {}

    def check(self, tool_name: str) -> dict[str, Any] | None:
        self.counts[tool_name] = self.counts.get(tool_name, 0)
        self.counts["total_tool_calls"] = self.counts.get("total_tool_calls", 0)
        total_limit = self.budgets.get("total_tool_calls")
        scoped_limit = self.budgets.get(tool_name)
        if total_limit is not None and self.counts["total_tool_calls"] >= total_limit:
            return {"scope": "total_tool_calls", "used": self.counts["total_tool_calls"], "limit": total_limit}
        if scoped_limit is not None and self.counts[tool_name] >= scoped_limit:
            return {"scope": tool_name, "used": self.counts[tool_name], "limit": scoped_limit}
        self.counts[tool_name] += 1
        self.counts["total_tool_calls"] += 1
        return None


def domain_allowed(
    url: str,
    allowed_domains: tuple[str, ...],
    parent_url: str | None = None,
    *,
    allow_linked_domains: bool = False,
) -> tuple[bool, str]:
    """Check whether the URL itself is inside the explicit source boundary.

    By default this is a strict allowlist. When allow_linked_domains is enabled,
    a URL linked from an already allowed parent domain may also be fetched. That
    mirrors the original scout/reviewer test harness pattern for officially
    linked vendor or GIS surfaces while keeping the default conservative.
    """

    host = (urlparse(url).hostname or "").lower()
    parent_host = (urlparse(parent_url).hostname or "").lower() if parent_url else ""
    if not host:
        return False, "URL has no host"
    domains = tuple(_normalize_domain(domain) for domain in allowed_domains)
    if any(domain and (host == domain or host.endswith("." + domain)) for domain in domains):
        return True, "Host is in allowed_domains"
    if allow_linked_domains and parent_host and any(domain and (parent_host == domain or parent_host.endswith("." + domain)) for domain in domains):
        return True, "Host is linked from an allowed parent domain"
    return False, "Host is outside allowed_domains"


def fetch_url(
    store: RunStore,
    *,
    url: str,
    allowed_domains: tuple[str, ...],
    parent_url: str | None = None,
    reason: str | None = None,
    allow_linked_domains: bool = False,
) -> dict[str, Any]:
    started = monotonic()
    input_json = {"url": url, "parent_url": parent_url, "reason": reason}
    allowed, boundary_reason = domain_allowed(url, allowed_domains, parent_url=parent_url, allow_linked_domains=allow_linked_domains)
    if not allowed:
        result = {"status": "skipped", "reason": boundary_reason, "url": url}
        _log(store, "fetch_url", "skipped", input_json, result, started)
        return result
    try:
        response, redirect_history = _get_with_allowed_redirects(url, allowed_domains, allow_linked_domains=allow_linked_domains)
        text = response.text
        artifact = store.save_artifact(
            source_url=url,
            parent_url=parent_url,
            artifact_type="fetched_page",
            text=text,
            metadata={
                "http_status": response.status_code,
                "final_url": str(response.url),
                "content_type": response.headers.get("content-type"),
                "redirect_history": redirect_history,
            },
        )
        result = {
            "status": "succeeded" if response.status_code < 400 else "failed",
            "artifact_id": artifact.artifact_id,
            "url": url,
            "final_url": str(response.url),
            "http_status": response.status_code,
            "content_type": response.headers.get("content-type"),
            "boundary_reason": boundary_reason,
        }
        _log(store, "fetch_url", result["status"], input_json, result, started, artifact_id=artifact.artifact_id)
        return result
    except Exception as exc:
        result = {"status": "failed", "error_type": type(exc).__name__, "message": str(exc), "url": url}
        _log(store, "fetch_url", "failed", input_json, result, started)
        return result


def _get_with_allowed_redirects(
    url: str,
    allowed_domains: tuple[str, ...],
    *,
    allow_linked_domains: bool,
) -> tuple[httpx.Response, list[dict[str, Any]]]:
    current_url = url
    history: list[dict[str, Any]] = []
    headers = {"user-agent": "agentic-scout-review/0.1"}

    for _ in range(6):
        response = httpx.get(current_url, follow_redirects=False, timeout=20.0, headers=headers)
        location = response.headers.get("location")
        if response.status_code not in {301, 302, 303, 307, 308} or not location:
            return response, history

        next_url = urljoin(str(response.url), location)
        allowed, reason = domain_allowed(next_url, allowed_domains, parent_url=str(response.url), allow_linked_domains=allow_linked_domains)
        history.append({"url": str(response.url), "http_status": response.status_code, "location": next_url, "allowed": allowed, "reason": reason})
        if not allowed:
            raise ValueError(f"Redirect target is outside allowed_domains: {next_url}")
        current_url = next_url

    raise ValueError("Too many redirects")


def parse_artifact_links(store: RunStore, *, artifact_id: str) -> dict[str, Any]:
    started = monotonic()
    input_json = {"artifact_id": artifact_id}
    try:
        artifact = store.artifact(artifact_id)
        base_url = artifact.metadata.get("final_url") or artifact.source_url or ""
        parser = _LinkParser(base_url)
        parser.feed(artifact.text_preview)
        links = parser.links
        result = {"status": "succeeded", "artifact_id": artifact_id, "link_count": len(links), "links": _dedupe_links(links)[:80]}
        _log(store, "parse_artifact_links", "succeeded", input_json, result, started, artifact_id=artifact_id)
        return result
    except Exception as exc:
        result = {"status": "failed", "error_type": type(exc).__name__, "message": str(exc)}
        _log(store, "parse_artifact_links", "failed", input_json, result, started)
        return result


def extract_urls_from_artifact(store: RunStore, *, artifact_id: str, contains: str | None = None) -> dict[str, Any]:
    started = monotonic()
    input_json = {"artifact_id": artifact_id, "contains": contains}
    try:
        artifact = store.artifact(artifact_id)
        urls = []
        for match in URL_RE.finditer(artifact.text_preview):
            url = match.group(0).rstrip(").,;]}'\"")
            if contains and contains.lower() not in url.lower():
                continue
            if url not in urls:
                urls.append(url)
        result = {"status": "succeeded", "artifact_id": artifact_id, "url_count": len(urls), "urls": urls[:80]}
        _log(store, "extract_urls_from_artifact", "succeeded", input_json, result, started, artifact_id=artifact_id)
        return result
    except Exception as exc:
        result = {"status": "failed", "error_type": type(exc).__name__, "message": str(exc)}
        _log(store, "extract_urls_from_artifact", "failed", input_json, result, started)
        return result


def _dedupe_links(links: list[dict[str, str]]) -> list[dict[str, str]]:
    seen = set()
    out = []
    for link in links:
        if link["url"] in seen:
            continue
        seen.add(link["url"])
        out.append(link)
    return out


def _normalize_domain(domain: str) -> str:
    return domain.strip().lower().removeprefix("http://").removeprefix("https://").split("/")[0]


def _log(store: RunStore, tool_name: str, status: str, input_json: dict[str, Any], output: dict[str, Any], started: float, artifact_id: str | None = None) -> None:
    store.log_tool_call(
        {
            "tool_name": tool_name,
            "status": status,
            "artifact_id": artifact_id,
            "input": input_json,
            "output": output,
            "latency_ms": int((monotonic() - started) * 1000),
        }
    )


class _LinkParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.links: list[dict[str, str]] = []
        self._active_href: str | None = None
        self._active_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        attrs_dict = {key.lower(): value for key, value in attrs}
        href = attrs_dict.get("href")
        if not href:
            return
        self._active_href = urljoin(self.base_url, href)
        self._active_text = []

    def handle_data(self, data: str) -> None:
        if self._active_href:
            self._active_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() != "a" or not self._active_href:
            return
        if self._active_href.startswith(("http://", "https://")):
            label = " ".join(" ".join(self._active_text).split())[:240]
            self.links.append({"url": self._active_href, "label": label})
        self._active_href = None
        self._active_text = []
