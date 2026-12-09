"""openFDA client: throttle, retry, gzip cache, manifest, offline replay."""
from __future__ import annotations

import gzip
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from .audit import Audit
from .config import API_URL


class RetryableStatus(Exception):
    pass


class OfflineMiss(Exception):
    pass


def _retryable(e: BaseException) -> bool:
    return isinstance(e, (RetryableStatus, httpx.TransportError))


class OpenFDA:
    def __init__(self, cache_dir: Path, audit: Audit, offline: bool = False, rate_per_s: float = 4.0):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.manifest = cache_dir / "manifest.jsonl"
        self.audit = audit
        self.offline = offline
        self.min_gap = 1.0 / rate_per_s
        self._last = 0.0
        self.client = None if offline else httpx.Client(timeout=120)
        self.data_date: str | None = None

    @staticmethod
    def url_for(params: dict) -> str:
        return API_URL + "?" + urlencode(sorted(params.items()))

    def _throttle(self) -> None:
        gap = time.monotonic() - self._last
        if gap < self.min_gap:
            time.sleep(self.min_gap - gap)
        self._last = time.monotonic()

    @retry(retry=retry_if_exception(_retryable), stop=stop_after_attempt(5),
           wait=wait_exponential(multiplier=1, min=2, max=30), reraise=True)
    def _fetch(self, url: str) -> tuple[int, dict]:
        self._throttle()
        r = self.client.get(url)
        if r.status_code == 429 or r.status_code >= 500:
            raise RetryableStatus(f"HTTP {r.status_code}")
        return r.status_code, r.json()

    def get(self, params: dict, purpose: str, agent: str) -> dict:
        """Return the JSON body. 404 'No matches found' is returned as an empty result."""
        url = self.url_for(params)
        sha = hashlib.sha256(url.encode()).hexdigest()
        path = self.cache_dir / f"{sha}.json.gz"
        if path.exists():
            rec = json.loads(gzip.decompress(path.read_bytes()))
            self.audit.counts["api_cache"] += 1
            self.audit.log("api_call", agent=agent, purpose=purpose, url=url, sha256=sha,
                           status=rec["status"], source="cache")
        else:
            if self.offline:
                raise OfflineMiss(f"offline mode: no cached response for {url}")
            status, body = self._fetch(url)
            rec = {"url": url, "params": params, "status": status,
                   "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "body": body}
            raw = json.dumps(rec).encode()
            path.write_bytes(gzip.compress(raw))
            with self.manifest.open("a") as f:
                f.write(json.dumps({"sha256": sha, "url": url, "params": params, "status": status,
                                    "fetched_at": rec["fetched_at"], "file": path.name,
                                    "body_sha256": hashlib.sha256(raw).hexdigest()}) + "\n")
            self.audit.counts["api_live"] += 1
            self.audit.log("api_call", agent=agent, purpose=purpose, url=url, sha256=sha,
                           status=status, source="live")
        body = rec["body"]
        status = rec["status"]
        if status == 404 and body.get("error", {}).get("code") == "NOT_FOUND":
            return {"meta": {"results": {"total": 0}}, "results": []}
        if status != 200:
            raise RuntimeError(f"openFDA error {status} for {url}: {body.get('error')}")
        lu = body.get("meta", {}).get("last_updated")
        if lu:
            self.data_date = lu
        return body

    def total(self, search: str, purpose: str, agent: str) -> int:
        body = self.get({"search": search, "limit": 1}, purpose, agent)
        return int(body["meta"]["results"]["total"])

    def count(self, search: str, field: str, purpose: str, agent: str, limit: int | None = None) -> dict:
        params = {"search": search, "count": field}
        if limit:
            params["limit"] = limit
        body = self.get(params, purpose, agent)
        return {str(x.get("term", x.get("time"))): int(x["count"]) for x in body.get("results", [])}
