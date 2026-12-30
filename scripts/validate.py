# -*- coding: utf-8 -*-
"""Phase 2 T2-2: 和訳/index.html・LICENSE・OGP・FTPスクリプトの検証。"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "和訳" / "index.html"
LICENSE = ROOT / "LICENSE"
OGP = ROOT / "assets" / "ogp.png"
CANONICAL = "https://aki-asahi.com/hobby/史書/河南志/index.html"
SECTIONS = ["京城門坊街隅古跡", "周城古跡", "後漢城闕古跡", "魏城闕古跡", "晉城闕古跡", "後魏城闕古跡", "隋城闕古跡", "唐城闕古跡", "宋城闕古跡"]

errors = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        errors.append(msg)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    check(HTML_PATH.exists(), "和訳/index.html がありません")
    if not HTML_PATH.exists():
        print("checks=1 errors=1")
        print("ERROR: 和訳/index.html がありません")
        return 1
    raw = HTML_PATH.read_text(encoding="utf-8")
    soup = BeautifulSoup(raw, "html.parser")

    # --- T2-2 head / OGP / canonical / noscript ---
    check(soup.html.get("lang") == "ja", "html langがjaでない")
    title = soup.title.get_text(strip=True) if soup.title else ""
    check("河南志" in title and "和訳" in title, "title不正")
    desc = soup.find("meta", attrs={"name": "description"})
    check(desc is not None and len(desc.get("content", "")) > 80, "description不足")
    check(soup.find("link", rel="canonical") is not None and soup.find("link", rel="canonical").get("href") == CANONICAL, "canonical不正")
    for prop in ("og:type", "og:title", "og:description", "og:url", "og:image", "og:site_name", "og:locale"):
        check(soup.find("meta", attrs={"property": prop}) is not None, f"{prop}なし")
    check(soup.find("meta", attrs={"property": "og:url"}).get("content") == CANONICAL, "og:url不正")
    check(soup.find("meta", attrs={"property": "og:image"}).get("content") == CANONICAL.replace("index.html", "assets/ogp.png"), "og:image不正")
    for name in ("twitter:card", "twitter:title", "twitter:description", "twitter:image"):
        check(soup.find("meta", attrs={"name": name}) is not None, f"{name}なし")
    check(soup.find("meta", attrs={"name": "license"}) is not None, "meta licenseなし")
    noscript = soup.find("noscript")
    check(noscript is not None and "JavaScript" in noscript.get_text(), "noscriptなし")
    check(len(soup.find_all("script", src=True)) == 0, "外部script srcあり（単一HTMLでない）")
    check(len(soup.find_all("link", rel="stylesheet")) == 0, "外部stylesheetあり（単一HTMLでない）")

    # --- T2-1 左窓: 行・アンカー ---
    rows = soup.select(".t-row")
    ids = [r.get("id") for r in rows]
    check(len(rows) == 2003, f"t-rowが2003行でない: {len(rows)}")
    check(ids == [f"L{i:04d}" for i in range(1, 2004)], "行アンカーL0001..L2003が連番でない")
    check(all(r.get("data-line-id") == r.get("id") for r in rows), "data-line-idとidが不一致")
    secs = Counter(r.get("data-section") for r in rows)
    check(set(secs) == set(SECTIONS), f"data-section不正: {set(secs)}")
    split = json.loads((ROOT / "原文" / "行対応表.json").read_text(encoding="utf-8"))["rows"]
    row_by_id = {r["line_id"]: r for r in split}
    exp_sec = Counter(r["section"] for r in split)
    check(secs == exp_sec, f"部別行数不一致: {dict(secs)} vs {dict(exp_sec)}")
    check(len(set(r.get("data-row-idx") for r in rows)) == 2003, "data-row-idx重複")
    translated = [r for r in rows if r.get("data-scope") == "translate"]
    check(len(translated) == 2003, f"翻訳対象行が2003でない: {len(translated)}")
    check(all(r.select_one(".translation-line") is not None and r.select_one(".translation-line").get_text(strip=True) for r in translated), "訳文のない行がある")
    check(all(r.select_one(".original-inline") is not None for r in rows), "原文表示要素のない行がある")
    # 原文照合（代表行）
    for lid in ("L0001", "L0002", "L0032", "L1529", "L1985", "L2003"):
        el = soup.find(id=lid)
        # HTML内の原文はスパン分割されるため、テキスト比較は空白除去で行う
        norm = lambda s: re.sub(r"\s+", "", s)
        check(el is not None and norm(row_by_id[lid]["text"]) in norm(el.get_text()), f"{lid} の原文がHTMLにない")
    check(soup.select_one("#L0001") is not None and "data-line-id" in soup.select_one("#L0001").attrs, "アンカー#L0001なし")
    # 割り注・訳者補足・欠字の色分け要素
    check(len(soup.select(".orig-note")) >= 867, f"orig-noteが少なすぎる: {len(soup.select('.orig-note'))}")
    check(len(soup.select(".tr-supp")) >= 1, "tr-supp（訳者補足）要素なし")
    check(len(soup.select(".cbox")) >= 120, f"cboxが少なすぎる: {len(soup.select('.cbox'))}")
    tr_rows = json.loads((ROOT / "和訳" / "河南志_和訳.json").read_text(encoding="utf-8"))["rows"]
    tr_by_id = {r["line_id"]: r["translation"] for r in tr_rows}
    # 1スパンに複数口が入るため、lacuna要素数は原文・訳文それぞれの□数+連続口スパン数
    exp_spans = 0
    for r in split:
        for txt in (r["text"], tr_by_id.get(r["line_id"], "")):
            exp_spans += txt.count("□") + len(re.findall("口{2,}", txt))
    check(len(soup.select(".t-row .lacuna")) == exp_spans, f"lacuna要素数が不一致: {len(soup.select('.t-row .lacuna'))} vs {exp_spans}")
    check("□" in soup.select_one("#L1985").get_text() and "口" in soup.select_one("#L1985").get_text(), "欠字が表示されていない")

    # --- 校注 ---
    note_els = soup.select(".note-line")
    check(len(note_els) == 20, f"校注要素が20件でない: {len(note_els)}")
    check({n.get("data-note-id") for n in note_els} == {f"N{i:03d}" for i in range(1, 21)}, "校注IDがN001..N020でない")

    # --- 右窓: 解説カード ---
    cards = soup.select(".comm-card")
    check(len(cards) == 20, f"解説カードが20枚でない: {len(cards)}")
    card_ids = {c.get("id") for c in cards}
    check("card-source" in card_ids, "出典カード #card-source なし")
    check("card-overview" in card_ids, "概要カード #card-overview なし")
    cats = Counter(c.get("data-cat") for c in cards)
    check(set(cats) == {"intro", "section", "theme", "geo", "source"}, f"カードカテゴリ不正: {dict(cats)}")
    check(cats["section"] == 9, f"部別カードが9枚でない: {cats['section']}")
    right_text = soup.select_one("#pane-right").get_text(" ", strip=True)
    for needle in ("1,642", "120", "226", "32", "98", "99", "110", "21", "34", "要確認", "推定同定", "底本未確定", "Wikisource", "revid 2631972", "暫定底本", "高敏点校", "中華書局1994", "永樂大典", "元代重編本系統", "1959年論文・圖説は除外", "AI翻訳を含む", "独自翻訳", "CC BY-SA 4.0", "唐兩京城坊考", "洛陽ミクロGIS", "愛宕元"):
        check(needle in right_text, f"解説カードに必須語なし: {needle}")
    check("20件" in right_text, "校注件数の記載なし")
    check("要確認" in right_text and "未収録" in right_text, "要確認・未収録の記載なし")

    # --- 操作・ナビゲーション ---
    check(soup.select_one("#volume-select") is not None and len(soup.select("#volume-select option")) == 9, "部切替select不正")
    check(soup.select_one("#volume-prev") is not None and soup.select_one("#volume-next") is not None, "部前後ボタンなし")
    check(len(soup.select("#year-jump-select option[data-target-volume]")) == 9, "部ジャンプのoptionなし")
    check(soup.select_one("#toc") is not None, "目次#tocなし")
    toc_links = soup.select("#toc a[data-jump-line]")
    check(len(toc_links) == 9, f"目次の部リンクが9件でない: {len(toc_links)}")
    check(soup.select_one("#novel-font-range") is not None and soup.select_one("#novel-font-minus") is not None and soup.select_one("#novel-font-plus") is not None, "文字サイズUIなし")
    modes = {b.get("data-mode") for b in soup.select("[data-mode]")}
    check(modes == {"left", "split", "right"}, f"表示モード切替不正: {modes}")
    check(soup.select_one("#btn-sync-toggle") is not None and soup.select_one("#comm-filter-count") is not None, "追従/絞り込みUIなし")

    # --- ポータル・GISリンク ---
    portal = soup.select_one("#portal-back-link")
    check(portal is not None and "史書.html" in portal.get("href", ""), "ポータルへのパンくずなし")
    hrefs = [a.get("href", "") for a in soup.find_all("a")]
    check(any("洛陽伽藍記/map/index.html" in h for h in hrefs), "洛陽ミクロGISリンクなし")
    check(any("唐兩京城坊考/index.html" in h for h in hrefs), "唐兩京城坊考リンクなし")
    check(soup.select_one("#gis-link") is not None, "ヘッダーGISリンクIDなし")
    tids = set(ids)
    for a in soup.select("[data-jump-line]"):
        check(a.get("data-jump-line") in tids, f"data-jump-lineの参照先不在: {a.get('data-jump-line')}")

    # --- LICENSE / OGP / FTP ---
    check(LICENSE.exists(), "LICENSEなし")
    lic = LICENSE.read_text(encoding="utf-8") if LICENSE.exists() else ""
    for needle in ("CC BY-SA 4.0", "底本は未確定", "Wikisource", "revid 2631972", "暫定底本", "高敏", "中華書局", "永樂大典", "元代重編本系統", "1959年", "除外", "AI翻訳を含む", "独自翻訳", "愛宕元", "利用条件"):
        check(needle in lic, f"LICENSEに必須語なし: {needle}")
    check(OGP.exists(), "assets/ogp.pngなし")
    if OGP.exists():
        with Image.open(OGP) as im:
            check(im.size == (1200, 630) and im.format == "PNG", f"OGP画像が1200x630 PNGでない: {im.size} {im.format}")
    ftp_script = ROOT / "scripts" / "ftp_upload_henanzhi.py"
    check(ftp_script.exists(), "FTPスクリプトなし")
    fsrc = ftp_script.read_text(encoding="utf-8") if ftp_script.exists() else ""
    check("/public_html/hobby/史書/河南志" in fsrc, "FTP宛先が不正")
    check("--dry-run" in fsrc and "WHITELIST" in fsrc, "FTPホワイトリスト/dry-runなし")
    check("FTP_PASS" in fsrc and not re.search(r"FTP_PASS\s*=\s*['\"][^'\"]+['\"]", fsrc), "FTP認証情報の直書きあり")
    check(len(re.findall(r'WHITELIST\s*=\s*\[(.*?)\]', fsrc, re.S)) == 1 and fsrc.count('("index.html"') == 1 and fsrc.count('("ogp.png"') == 1, "FTPホワイトリストが2件でない")
    check('("ogp.png", "assets/ogp.png", "assets/ogp.png")' in fsrc, "OGP画像のFTP宛先がassets/ogp.pngでない")

    print(f"checks={checks} errors={len(errors)}")
    for e in errors[:50]:
        print("ERROR:", e)
    if errors:
        print(f"... 他 {max(0, len(errors) - 50)} 件")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
