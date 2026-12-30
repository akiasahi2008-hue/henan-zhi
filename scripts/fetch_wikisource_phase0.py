# -*- coding: utf-8 -*-
"""Wikisource「河南志」の生wikitext・メタデータを取得して保存する（Phase 0 / 再現用）。

- 取得元: https://zh.wikisource.org/wiki/河南志
- 保存先: 原文/候補A_Wikisource/raw/
  - 河南志_rev<revid>.wikitext.txt  … 生wikitext（無改変）
  - source_meta.json                … revid・取得日時・URL・ライセンス表示など
- 既に raw が存在し、--refresh を付けない場合は再取得しない（オフライン再現のため）。
- 認証情報は扱わない。User-Agent に連絡先URLを含めない（環境変数 WIKISOURCE_UA で上書き可）。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "原文", "候補A_Wikisource", "raw")
META_PATH = os.path.join(OUT_DIR, "source_meta.json")
PAGE_TITLE = "河南志"
API = "https://zh.wikisource.org/w/api.php"
PAGE_URL = "https://zh.wikisource.org/wiki/河南志"
USER_AGENT = os.environ.get("WIKISOURCE_UA", "HenanZhi-Phase0/1.0 (research; local reproducibility script)")


def fetch():
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "titles": PAGE_TITLE,
        "prop": "revisions|info|categories|templates",
        "rvprop": "content|timestamp|ids|size|user|comment",
        "rvslots": "main",
        "inprop": "url",
        "cllimit": "max",
        "tllimit": "max",
        "redirects": "1",
    }
    r = s.get(API, params=params, timeout=60)
    r.raise_for_status()
    data = r.json()
    pages = data.get("query", {}).get("pages", [])
    if not pages:
        raise RuntimeError("ページが見つからない: " + PAGE_TITLE)
    page = pages[0]
    if page.get("missing"):
        raise RuntimeError("ページが存在しない: " + PAGE_TITLE)

    rev = page["revisions"][0]
    wikitext = rev["slots"]["main"]["content"]

    # ライセンス・フッターの根拠確認用に、パース結果から関連文言を抽出する
    parsed = s.get(
        API,
        params={"action": "parse", "format": "json", "formatversion": "2", "page": PAGE_TITLE, "prop": "text|revid|displaytitle"},
        timeout=60,
    ).json().get("parse", {})
    html = parsed.get("text", "")
    license_snippets = {}
    for key in ("public domain", "公有領域", "Public domain", "元朝作品"):
        idx = html.find(key)
        if idx >= 0:
            license_snippets[key] = html[max(0, idx - 300): idx + 300]

    meta = {
        "candidate": "候補A Wikisource",
        "page_title": page["title"],
        "page_url": PAGE_URL,
        "page_id": page.get("pageid"),
        "fetched_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "revid": rev["revid"],
        "rev_timestamp": rev.get("timestamp"),
        "rev_user": rev.get("user"),
        "rev_size_bytes": rev.get("size"),
        "rev_comment": rev.get("comment"),
        "wikitext_chars": len(wikitext),
        "wikitext_sha256": __import__("hashlib").sha256(wikitext.encode("utf-8")).hexdigest(),
        "categories": sorted(c["title"] for c in page.get("categories", [])),
        "templates": sorted(t["title"] for t in page.get("templates", [])),
        "parsed_revid": parsed.get("revid"),
        "license_display_snippets": license_snippets,
        "raw_file": "",
        "notes": [
            "生wikitextは無改変で保存する。",
            "ライセンス表示はMediaWikiのパース結果に含まれる文言から機械抽出した（判定は 原文/利用条件記録.md を参照）。",
        ],
    }
    return wikitext, meta


def main():
    force = "--refresh" in sys.argv
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(META_PATH) and not force:
        meta = json.load(open(META_PATH, encoding="utf-8"))
        raw = os.path.join(OUT_DIR, meta["raw_file"])
        if meta.get("raw_file") and os.path.exists(raw):
            print("skip (already fetched):", raw, "revid", meta["revid"])
            return
    wikitext, meta = fetch()
    fname = f"河南志_rev{meta['revid']}.wikitext.txt"
    raw_path = os.path.join(OUT_DIR, fname)
    with open(raw_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(wikitext)
    meta["raw_file"] = fname
    with open(META_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("saved:", raw_path, "chars", len(wikitext), "sha256", meta["wikitext_sha256"][:16])


if __name__ == "__main__":
    main()
