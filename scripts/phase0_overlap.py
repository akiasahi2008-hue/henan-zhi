# -*- coding: utf-8 -*-
"""河南志 Phase 0: 坊名三者突合・時代別施設概数・既存出典/GISとの重複率。

入力:
  - 原文/候補A_Wikisource/河南志_本文_整形原文.txt（整形原文9部）
  - ../唐兩京城坊考/解説/抽出_卷五.json（巻五抽出：寺観50・邸宅官署491・坊108）
  - ../唐兩京城坊考/原文/候補B_ctext_273359/卷五.txt（文字n-gram対照）
  - ../洛陽伽藍記/map/data/tang.json / tang_facilities.json（読み取りのみ）
出力:
  - 原文/phase0_fang_crosswalk.json / .csv（120坊の三者突合表）
  - 原文/phase0_overlap.json（重複率・時代別概数・GIS材料見積もり）
"""
from __future__ import annotations

import collections
import csv
import difflib
import json
import os
import re
import sys

import opencc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import phase0_build_source as p  # noqa: E402

TANG_ROOT = os.path.join(os.path.dirname(ROOT), "唐兩京城坊考")
LUOYANG_MAP = os.path.join(os.path.dirname(ROOT), "洛陽伽藍記", "map")
CAND_DIR = os.path.join(ROOT, "原文", "候補A_Wikisource")
MAIN_TXT = os.path.join(CAND_DIR, "河南志_本文_整形原文.txt")
RAW_META = os.path.join(CAND_DIR, "raw", "source_meta.json")

OUT_OVERLAP = os.path.join(ROOT, "原文", "phase0_overlap.json")
OUT_CROSS_JSON = os.path.join(ROOT, "原文", "phase0_fang_crosswalk.json")
OUT_CROSS_CSV = os.path.join(ROOT, "原文", "phase0_fang_crosswalk.csv")

CC = opencc.OpenCC("t2s")

# ---------------------------------------------------------------- 坊名抽出


def top_cbox(text: str):
    """割り注 〈…〉 の外側にある CBox だけを抽出（入れ子の 〈〉 対応）。"""
    out, depth = [], 0
    for ch in text:
        if ch == "〈":
            depth += 1
            continue
        if ch == "〉":
            depth = max(0, depth - 1)
            continue
        if depth == 0:
            out.append(ch)
    return re.findall(r"【([^】]+)】", "".join(out))


def strip_fang(n: str) -> str:
    return n[:-1] if n.endswith("坊") else n


def norm_fang(n: str) -> str:
    return strip_fang(n).replace("雒", "洛")


def extract_jingcheng_fangs():
    meta = json.load(open(RAW_META, encoding="utf-8"))
    raw = open(os.path.join(CAND_DIR, "raw", meta["raw_file"]), encoding="utf-8").read()
    blocks, conv = p.parse_blocks(raw)
    jing = p.split_sections(blocks)[0]

    headings, groups, prose_line = [], [], None
    group = 1
    for b in jing["blocks"]:
        if b["type"] != "paragraph":
            continue
        t = b["text"]
        if t.startswith("明教、宜人"):
            prose_line = t
        if b.get("indented"):
            if t.startswith("右定鼎街東"):
                groups.append({"group": 1, "summary_text": t, "declared_count": 27, "line_no": b["line_no"]})
                group = 2
            elif t.startswith("右長夏街之東"):
                groups.append({"group": 2, "summary_text": t, "declared_count": 44, "line_no": b["line_no"]})
                group = 3
            elif t.startswith("右定鼎門街西"):
                groups.append({"group": 3, "summary_text": t, "declared_count": 17, "line_no": b["line_no"]})
                group = 4
            elif t.startswith("〈以下至劉濤宅"):
                # これは小結ではなく注記（失處所の注）。group 4 は継続。
                pass
            elif t.startswith("右洛水之北、東城之東"):
                groups.append({"group": 4, "summary_text": t, "declared_count": 32, "line_no": b["line_no"]})
            continue
        cbs = top_cbox(t)
        if cbs:
            assert len(cbs) == 1, (b["line_no"], cbs)
            headings.append({
                "no": len(headings) + 1, "group": group, "name": cbs[0],
                "line_no": b["line_no"], "heading_form": "CBox",
            })
        elif t.startswith("半已西道術坊"):
            headings.append({
                "no": len(headings) + 1, "group": group, "name": "道術坊",
                "line_no": b["line_no"], "heading_form": "本文プレーン（CBox欠落）",
            })
    assert len(headings) == 120
    # CBoxのうち割り注内（見出しではない）のもの
    in_notes = []
    for b in jing["blocks"]:
        if b["type"] != "paragraph" or b.get("indented"):
            continue
        for m in re.finditer(r"【([^】]+)】", b["text"]):
            if m.group(1) not in [c for c in top_cbox(b["text"])]:
                in_notes.append({"name": m.group(1), "line_no": b["line_no"]})
    return headings, groups, prose_line, in_notes


def parse_prose_list(prose_line: str):
    tokens = [x.strip() for x in re.split("[、。]", prose_line) if x.strip()]
    out = []
    for tok in tokens:
        if tok == "永通利仁":
            out.append("永通")
            out.append("利仁")
        else:
            out.append(tok)
    return tokens, out


def align_prose(headings, prose):
    n, m = len(headings), len(prose)

    def sim(a, b):
        a, b = strip_fang(a), b
        if a == b:
            return 10
        if len(a) == len(b) and sum(1 for x, y in zip(a, b) if x == y) >= 1:
            return 5
        if set(a) & set(b):
            return 3
        return -3

    NEG = -10 ** 9
    gap = -2
    dp = [[NEG] * (m + 1) for _ in range(n + 1)]
    bt = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            best, op = NEG, None
            if i > 0 and dp[i - 1][j] + gap > best:
                best, op = dp[i - 1][j] + gap, ("del", i - 1, j)
            if j > 0 and dp[i][j - 1] + gap > best:
                best, op = dp[i][j - 1] + gap, ("ins", i, j - 1)
            if i > 0 and j > 0 and dp[i - 1][j - 1] + sim(headings[i - 1]["name"], prose[j - 1]) > best:
                s = sim(headings[i - 1]["name"], prose[j - 1])
                best, op = dp[i - 1][j - 1] + s, ("match", i - 1, j - 1)
            dp[i][j], bt[i][j] = best, op
    i, j = n, m
    res = []
    while i > 0 or j > 0:
        op, pi, pj = bt[i][j]
        if op == "match":
            res.append(("match", pi, pj, sim(headings[pi]["name"], prose[pj])))
            i, j = pi, pj
        elif op == "del":
            res.append(("del", pi, None, None))
            i, j = pi, j
        else:
            res.append(("ins", None, pj, None))
            i, j = i, pj
    return res[::-1]


def build_fang_crosswalk():
    headings, groups, prose_line, in_notes = extract_jingcheng_fangs()
    tokens, prose = parse_prose_list(prose_line)
    align = align_prose(headings, prose)

    prose_map = {}
    prose_missing = []
    prose_variant = []
    for op, hi, pj, score in align:
        if op == "match":
            prose_map[hi] = (pj, score, prose[pj])
            if score < 10:
                prose_variant.append((hi, prose[pj]))
        elif op == "del":
            prose_missing.append(headings[hi]["name"])
    assert len(prose) == len([x for x in align if x[0] in ("match", "ins")])

    # 唐レイヤー108条目
    tang_data = json.load(open(os.path.join(TANG_ROOT, "解説", "抽出_卷五.json"), encoding="utf-8"))
    tang_names = [x["name"] for x in tang_data["items"] if x["category"] == "坊"]
    tang_map = {}
    used = set()
    for i, h in enumerate(headings):
        hn = norm_fang(h["name"])
        for j, t in enumerate(tang_names):
            if j not in used and norm_fang(t) == hn:
                tang_map[i] = (j, "一致", t)
                used.add(j)
                break
    # 表記異同（要確認）: 1文字違い・OCRノイズ
    variant_candidates = [
        (7, 7, "正乎/正平（字形・OCR疑い。本文注に「改平」とも）"),
        (11, 11, "旌善坊/旌善口坊（唐側抽出に「口」混入）"),
        (14, 14, "崇政坊/崇改坊（唐側OCR疑い）"),
        (18, 18, "惠調坊/惠訓坊（見出し側OCR疑い）"),
        (51, 46, "延福坊/廷福坊（冒頭リストは廷福、見出しは延福）"),
    ]
    for hi, tj, note in variant_candidates:
        assert hi not in tang_map and tj not in used
        tang_map[hi] = (tj, "表記異同（要確認）", tang_names[tj])
        used.add(tj)
    # 名稱からみて別字の可能性が高いもの（唐側玉雞・洛濱・本固本・嘉慶は河南志120坊に無い）
    tang_only = [t for j, t in enumerate(tang_names) if j not in used]

    rows = []
    for i, h in enumerate(headings):
        row = {
            "no": h["no"],
            "group": h["group"],
            "heading_name": h["name"],
            "heading_base": strip_fang(h["name"]),
            "heading_form": h["heading_form"],
            "heading_line_no_raw": h["line_no"],
        }
        # 冒頭リスト
        if i in prose_map:
            pj, score, pname = prose_map[i]
            row["prose_name"] = pname + "坊" if not pname.endswith("坊") else pname
            row["prose_index"] = pj + 1
            if score == 10:
                row["prose_status"] = "一致"
                row["prose_note"] = ""
            else:
                row["prose_status"] = "表記異同（要確認）"
                row["prose_note"] = f"見出し「{h['name']}」／冒頭リスト「{pname}」。原文は書き換えない（校注候補）。"
        else:
            row["prose_name"] = ""
            row["prose_index"] = None
            row["prose_status"] = "冒頭リストなし"
            row["prose_note"] = "冒頭120坊名リストにこの坊名が見当たらない（要確認）。"
        # 唐レイヤー
        if i in tang_map:
            tj, status, tname = tang_map[i]
            row["tang_name"] = tname
            row["tang_index"] = tj + 1
            row["tang_status"] = status
            row["tang_note"] = "" if status == "一致" else f"見出し「{h['name']}」／唐108条目「{tname}」（表記異同・要確認）。"
            # 温洛/溫雒 の正規化一致注記
            if strip_fang(h["name"]) != strip_fang(tname) and norm_fang(h["name"]) == norm_fang(tname):
                row["tang_status"] = "一致（雒→洛の正規化）"
                row["tang_note"] = f"見出し「{h['name']}」／唐108条目「{tname}」。字体差（洛/雒）のみ。"
                row["tang_match_kind"] = "正規化一致"
            elif status == "一致":
                row["tang_match_kind"] = "一致"
            else:
                row["tang_match_kind"] = "表記異同"
        else:
            row["tang_name"] = ""
            row["tang_index"] = None
            row["tang_status"] = "唐108条目になし"
            row["tang_note"] = "唐レイヤー108条目に対応する坊名なし（唐側の欠落・抽出漏れ、または宋代の増設・改称の可能性。要確認）。"
            row["tang_match_kind"] = "なし"
        rows.append(row)

    # グループ別集計
    grp_stats = []
    for g in sorted(groups, key=lambda x: x["group"]):
        gid = g["group"]
        actual = sum(1 for h in headings if h["group"] == gid)
        grp_stats.append({
            "group": gid,
            "summary_text": g["summary_text"],
            "declared_count": g["declared_count"],
            "heading_count": actual,
            "matches": actual == g["declared_count"],
        })
    total_declared = sum(g["declared_count"] for g in groups)
    total_heads = len(headings)
    assert total_declared == 120 and total_heads == 120

    # 校注候補一覧
    notes = []
    for r in rows:
        if r["prose_status"] == "表記異同（要確認）":
            notes.append({"no": r["no"], "type": "冒頭リストとの表記異同", "detail": r["prose_note"]})
        if r["prose_status"] == "冒頭リストなし":
            notes.append({"no": r["no"], "type": "冒頭リストに見当たらず", "detail": f"各条見出し「{r['heading_name']}」が冒頭リストにない。"})
        if r["tang_status"] == "表記異同（要確認）":
            notes.append({"no": r["no"], "type": "唐108条目との表記異同", "detail": r["tang_note"]})
        if r["tang_status"] == "唐108条目になし":
            notes.append({"no": r["no"], "type": "唐108条目になし", "detail": f"各条見出し「{r['heading_name']}」に対応する唐108条目なし。"})
        if r["heading_form"] != "CBox":
            notes.append({"no": r["no"], "type": "CBox欠落", "detail": f"見出し「{r['heading_name']}」は本文プレーンで、CBoxが付されていない。"})
    for n in in_notes:
        notes.append({"no": None, "type": "割り注内のCBox（見出しに数えない）", "detail": f"行{n['line_no']} の割り注内に CBox「{n['name']}」がある。坊見出し（120坊）には数えない。"})
    notes.append({"no": None, "type": "冒頭リストの連結・句読点", "detail": "冒頭リストに「永通利仁」が連結されている（見出しでは永通坊・利仁坊の2坊）。また「修業、。旌善」「景行。時邕」など句読点の乱れがある（原文のまま保持）。"})
    notes.append({"no": None, "type": "冒頭リストの欠落", "detail": "冒頭リストは120坊中、北市・鄰德・敦厚・修義・時泰の5坊を欠く（115名分）。"})
    notes.append({"no": None, "type": "唐108条目のみの坊名", "detail": "唐108条目のうち河南志120坊に対応しないもの: " + "、".join(tang_only) + "（嘉慶坊・洛濱坊は唐の坊として唐兩京城坊考本文に存在。本固本坊は西市の記載に由来する抽出とみられる。玉雞坊は唐坊で、河南志では承福坊の注に旧名として見える。いずれも要確認）。"})

    result = {
        "source": {
            "henanzhi": "候補A Wikisource 本文 京城門坊街隅古跡",
            "tang": "唐兩京城坊考 巻五 抽出（108坊）",
        },
        "summary": {
            "headings_total": total_heads,
            "subtotal_declared": [g["declared_count"] for g in grp_stats],
            "subtotal_actual": [g["heading_count"] for g in grp_stats],
            "subtotal_sum": total_declared,
            "subtotal_ok": total_declared == 120 and all(g["matches"] for g in grp_stats),
            "cbox_markers": 121,
            "cbox_heading_markers": 119,
            "cbox_in_notes": len(in_notes),
            "plain_heading_without_cbox": 1,
            "prose_tokens_raw": len(tokens),
            "prose_names_after_split": len(prose),
            "prose_exact": sum(1 for op, hi, pj, sc in align if op == "match" and sc == 10),
            "prose_variant": len(prose_variant),
            "prose_missing": len(prose_missing),
            "prose_missing_names": prose_missing,
            "tang_108_total": len(tang_names),
            "tang_exact_normalized": sum(1 for r in rows if r["tang_status"].startswith("一致")),
            "tang_variant": sum(1 for r in rows if r["tang_status"] == "表記異同（要確認）"),
            "tang_not_in_tang": sum(1 for r in rows if r["tang_status"] == "唐108条目になし"),
            "tang_only": tang_only,
            "match_rate_heading_to_tang_108": round((sum(1 for r in rows if r["tang_status"] != "唐108条目になし")) / 120 * 100, 1),
        },
        "groups": grp_stats,
        "rows": rows,
        "cbox_in_notes": in_notes,
        "notes_for_collation": notes,
    }
    with open(OUT_CROSS_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    with open(OUT_CROSS_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["no", "group", "各条見出し", "見出し形式", "生wikitext行", "冒頭120坊リスト", "冒頭照合", "唐レイヤー108条目", "唐照合", "校注候補・備考"])
        for r in rows:
            note = " / ".join(x for x in [r["prose_note"], r["tang_note"]] if x)
            w.writerow([r["no"], r["group"], r["heading_name"], r["heading_form"], r["heading_line_no_raw"],
                        r["prose_name"], r["prose_status"], r["tang_name"], r["tang_status"], note])
    return result


# ---------------------------------------------------------------- 施設名候補（概数）

SUF = "殿門|門樓|門|殿|宮|觀|寺|院|亭|堂|臺|台|樓|閣|橋|渠|池|園|苑|省|署|監|衛|府|倉|市|坊|廟|壇|學|館|洞|堰|潭|關|城|街|陌|里|局|庫|場|所"
PREFIX = re.compile(r"^(?:又北|又南|又東|又西|次東|次西|次南|次北|其東|其西|其南|其北|東面|西面|南面|北面|正中|正南|正北|正東|正西|從南第一|從北第一|從東第一|從西第一|從南|從北|從東|從西|次曰|又曰|曰|為|爲|有|內有|又有|在|於|至|自|當|對|抵|臨|名|號|稱|是|即|凡|其|內|之|而|及|與|旁|門內|殿內|宮內|城內|苑內|坊內|寺內|院內|殿東|殿西|殿南|殿北|宮東|宮西|宮南|宮北|門東|門西|門南|門北|街北|街南|坊南|坊北|橋南|橋西|園北|池北|池中|洲上|[東西南北]有|[東西南北]曰)+")
NUMJUNK = re.compile(r"^[0-9一二三四五六七八九十百千萬兩]+(?:坊|里|門|面|街|所|重|尺|步|丈|頃|區|間|年|月|日|人|家|餘|許|層|級|畝|柱|架|戶|户|亭)$")
FUNC = set("曰為爲有之而及與凡第共云等者也矣焉乎按據稱號謂")
GENERIC = {"城門", "宮城", "皇城", "京城", "都城", "外城", "内城", "東面", "西面", "南面", "北面", "城闕", "宮殿", "南北", "東西", "第一", "第二", "第三", "第四", "第五", "第六"}

CATS = [
    ("門", ("門", "門樓", "殿門")),
    ("殿", ("殿",)),
    ("宮觀寺院祠", ("宮", "觀", "寺", "院", "祠")),
    ("亭堂樓閣臺", ("亭", "堂", "樓", "閣", "臺", "台")),
    ("池園苑", ("池", "園", "苑")),
    ("橋渠堰潭等", ("橋", "渠", "堰", "潭", "洞")),
    ("官署礼制", ("省", "署", "監", "衛", "府", "倉", "館", "學", "壇", "廟", "局", "庫", "場", "所")),
    ("坊市街里", ("坊", "市", "街", "陌", "里")),
]


def clean_candidate(n: str) -> str:
    n = n.strip()
    for _ in range(5):
        n2 = PREFIX.sub("", n)
        if n2 == n:
            break
        n = n2
    n = re.sub(r"^[\u4e00-\u9fff]{1,4}(?:門|殿|宮|城|苑|坊|寺|院|街)(?:內|外)(?:有|曰)?", "", n)
    return n


def ok_candidate(n: str) -> bool:
    if len(n) < 2 or len(n) > 8:
        return False
    if NUMJUNK.match(n):
        return False
    if any(ch in FUNC for ch in n):
        return False
    if n in GENERIC:
        return False
    return re.search("(?:" + SUF + ")$", n) is not None


def cat_of(n: str) -> str:
    for c, sufs in CATS:
        if n.endswith(sufs):
            return c
    return "その他"


def extract_candidates(text: str):
    names = set()
    for line in text.split("\n\n"):
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("〈"):
            continue
        m = re.match(r"^([^。：，〈]{2,12})(?:。|：)", line)
        if m:
            h = clean_candidate(m.group(1))
            if ok_candidate(h):
                names.add(h)
    for m in re.finditer(r"(?:曰|爲|為|有)([\u4e00-\u9fff]{1,7}(?:" + SUF + "))", text):
        n = clean_candidate(m.group(1))
        if ok_candidate(n):
            names.add(n)
    return names


# ---------------------------------------------------------------- 文字n-gram・名称照合

def cjk_simplified(s: str) -> str:
    return re.sub(r"[^\u4e00-\u9fff]", "", CC.convert(s))


def ngram_stats(a: str, b: str, ns=(4, 6, 8, 10)):
    out = {}
    for n in ns:
        ga = {a[i:i + n] for i in range(len(a) - n + 1)}
        gb = {b[i:i + n] for i in range(len(b) - n + 1)}
        inter = ga & gb
        out[f"n{n}"] = {
            "henanzhi_to_tang_pct": round(len(inter) / len(ga) * 100, 1) if ga else 0,
            "tang_to_henanzhi_pct": round(len(inter) / len(gb) * 100, 1) if gb else 0,
        }
    return out


NAME_PFX = re.compile(r"^(?:又北|又南|又東|又西|次東|次西|次南|次北|其東|其西|其南|其北|東面|西面|南面|北面|門內|殿內|宮內|城內|苑內|從西|從東|從南|從北|從|又|次|其|曰|有|為|爲|內|之|在|於|至|自|當|對|抵|臨|入|出|過|正|中|東|西|南|北|上|下|前|後|左|右)+")
NAME_VARIANTS = [
    ("大府寺", "太府寺"), ("宏", "弘"), ("元元", "玄元"), ("麟跡", "麟趾"), ("鱗趾", "麟趾"),
    ("鱗跡", "麟趾"), ("雒", "洛"), ("布廟", "廟"), ("太子僕寺", "太僕寺"), ("景樂龍", "景雲龍"),
]


def name_candidates(name: str):
    s = re.sub(r"[^\u4e00-\u9fff]", "", CC.convert(name))
    cands = set()
    stack = [(s, 0)]
    while stack:
        cur, d = stack.pop()
        if len(cur) >= 2:
            cands.add(cur)
        if d > 4:
            continue
        for a, b in NAME_VARIANTS:
            if a in cur:
                stack.append((cur.replace(a, b), d + 1))
        t2 = NAME_PFX.sub("", cur)
        if t2 != cur:
            stack.append((t2, d + 1))
    return cands


def name_hit(name: str, haystack: str) -> bool:
    return any(c in haystack for c in name_candidates(name))


# ---------------------------------------------------------------- main

def main():
    main_txt = open(MAIN_TXT, encoding="utf-8").read()
    # 部ごとの本文（見出し行を除く）
    sec_texts = {}
    cur_title = None
    buf = []
    for line in main_txt.split("\n"):
        if line.startswith("# "):
            if cur_title:
                sec_texts[cur_title] = "\n".join(buf)
            cur_title = line[2:].strip()
            buf = []
        else:
            buf.append(line)
    if cur_title:
        sec_texts[cur_title] = "\n".join(buf)
    assert len(sec_texts) == 9

    # 1) 坊三者突合
    crosswalk = build_fang_crosswalk()

    # 2) 時代タグと施設名候補の概数
    era_tags = ["周", "漢", "魏", "晉", "北魏", "隋", "唐", "五代", "宋", "金", "元"]
    section_eras = {
        "京城門坊街隅古跡": ["隋", "唐", "五代", "宋"],
        "周城古跡": ["周"],
        "後漢城闕古跡": ["漢"],
        "魏城闕古跡": ["魏"],
        "晉城闕古跡": ["晉"],
        "後魏城闕古跡": ["北魏"],
        "隋城闕古跡": ["隋"],
        "唐城闕古跡": ["唐"],
        "宋城闕古跡": ["五代", "宋", "金", "元"],
    }
    sec_candidates = {}
    for title, txt in sec_texts.items():
        names = extract_candidates(txt)
        bycat = collections.Counter(cat_of(n) for n in names)
        sec_candidates[title] = {
            "eras": section_eras[title],
            "candidate_unique_count": len(names),
            "by_category": dict(sorted(bycat.items(), key=lambda x: -x[1])),
            "samples": {c: sorted(n for n in names if cat_of(n) == c)[:20] for c, _ in CATS},
        }
    # 京城部：明示的な時代マーカー
    jing = sec_texts["京城門坊街隅古跡"]
    jing_markers = {
        "坊数": 120,
        "隋有": jing.count("隋有"),
        "唐有": jing.count("唐有"),
        "今": jing.count("今"),
        "五代": jing.count("五代"),
        "後唐": jing.count("後唐"),
        "宋": jing.count("宋"),
        "國初": jing.count("國初"),
        "備考": "「隋有」「唐有」は坊注内の施設列挙の冒頭マーカー回数であり、施設の異なり数ではない。",
    }
    # 金・元の明示記述
    jin_yuan = []
    for title in ["周城古跡", "宋城闕古跡"]:
        txt = sec_texts[title]
        for kw in ["金初仍宋制", "元朝皆如舊制", "中京", "金昌府"]:
            for m in re.finditer(kw, txt):
                jin_yuan.append({"section": title, "keyword": kw, "context": txt[max(0, m.start() - 30): m.start() + 60].replace("\n", " ")})

    # 唐部の小節別候補数（GIS材料見積もり）
    meta = json.load(open(RAW_META, encoding="utf-8"))
    raw = open(os.path.join(CAND_DIR, "raw", meta["raw_file"]), encoding="utf-8").read()
    blocks, _conv = p.parse_blocks(raw)
    secs = p.split_sections(blocks)
    tang_paras = [b["text"] for b in secs[7]["blocks"] if b["type"] == "paragraph"]
    markers = ["宮城：", "上陽宮。", "皇城。", "東城。", "東都苑。", "洛漕諸渠："]
    starts = []
    for mk in markers:
        idx = next(i for i, t in enumerate(tang_paras) if t.startswith(mk))
        starts.append((mk.rstrip("。："), idx))
    tang_subsections = {}
    for k, (name, idx) in enumerate(starts):
        end = starts[k + 1][1] if k + 1 < len(starts) else len(tang_paras)
        sub_txt = "\n\n".join(tang_paras[idx:end])
        names = extract_candidates(sub_txt)
        tang_subsections[name] = {
            "paragraphs": end - idx,
            "candidate_unique_count": len(names),
            "samples": sorted(names)[:60],
        }

    # 3) 唐兩京城坊考 巻五との重複率
    hnz_c = cjk_simplified(main_txt)
    b1_path = os.path.join(TANG_ROOT, "原文", "候補B_ctext_273359", "卷五.txt")
    b2_path = os.path.join(TANG_ROOT, "原文", "候補B_ctext_2136684_畿輔叢書本", "卷五.txt")
    b1 = open(b1_path, encoding="utf-8").read()
    b2 = open(b2_path, encoding="utf-8").read()
    b2_body = re.sub(r"〈[^〉]*〉", "", b2)
    tang_ngram = {
        "B1_ctext273359_巻五全文": ngram_stats(hnz_c, cjk_simplified(b1)),
        "B2_ctext2136684_巻五全文": ngram_stats(hnz_c, cjk_simplified(b2)),
        "B2_ctext2136684_巻五本文のみ": ngram_stats(hnz_c, cjk_simplified(b2_body)),
    }
    tang_items = json.load(open(os.path.join(TANG_ROOT, "解説", "抽出_卷五.json"), encoding="utf-8"))["items"]
    name_overlap = {}
    for cat in ["坊", "寺観", "邸宅官署", "人物", "用語"]:
        items = [x["name"] for x in tang_items if x["category"] == cat]
        hits = [n for n in items if name_hit(n, hnz_c)]
        name_overlap[cat] = {
            "total": len(items),
            "hit": len(hits),
            "rate_pct": round(len(hits) / len(items) * 100, 1) if items else 0,
            "misses": [n for n in items if not name_hit(n, hnz_c)][:40],
        }

    # 4) 洛陽ミクロGIS 既存資料（読み取りのみ）
    gis = {}
    tf_path = os.path.join(LUOYANG_MAP, "data", "tang_facilities.json")
    if os.path.exists(tf_path):
        tf = json.load(open(tf_path, encoding="utf-8"))
        facs = tf["facilities"]
        unplaced = tf["unplaced"]
        hit_all = [x for x in facs if name_hit(x.get("name") or x.get("raw_name") or "", hnz_c)]
        hit_un = [x for x in unplaced if name_hit(x.get("name") or "", hnz_c)]
        by_loc = {}
        for loc, cnt in collections.Counter(x.get("location_name", "") for x in unplaced).most_common():
            lst = [x for x in unplaced if x.get("location_name", "") == loc]
            h = sum(1 for x in lst if name_hit(x.get("name") or "", hnz_c))
            by_loc[loc] = {"unplaced": len(lst), "name_in_henanzhi": h}
        gis = {
            "source": "洛陽伽藍記/map/data/tang_facilities.json（読み取りのみ・変更なし）",
            "existing_total": tf["summary"]["total"],
            "existing_placed": tf["summary"]["placed"],
            "existing_unplaced": tf["summary"]["unplaced"],
            "by_kind": tf["summary"]["by_kind"],
            "placed_by_kind": tf["summary"]["placed_by_kind"],
            "by_confidence": tf["summary"]["by_confidence"],
            "existing_facilities_name_in_henanzhi": {"hit": len(hit_all), "total": len(facs), "rate_pct": round(len(hit_all) / len(facs) * 100, 1)},
            "existing_unplaced_name_in_henanzhi": {"hit": len(hit_un), "total": len(unplaced), "rate_pct": round(len(hit_un) / len(unplaced) * 100, 1)},
            "unplaced_by_location": by_loc,
        }

    # 5) 除外範囲
    st = json.load(open(os.path.join(CAND_DIR, "整形原文_構造.json"), encoding="utf-8"))

    overlap_out = {
        "source": {
            "henanzhi": {"candidate": "候補A Wikisource 本文9部", "chars_cjk_simplified": len(hnz_c)},
            "tang_liangjing_chengfangkao": "唐兩京城坊考 巻五（洛陽）",
            "gis_map": "洛陽伽藍記/map/data/tang_facilities.json（読み取りのみ）",
        },
        "era_tags": era_tags,
        "era_note": "時代タグに金・元を追加。本文（特に宋城闕古跡・周城古跡）に金の中京金昌府・元朝皆如舊制などの記述があり、宋敏求原本そのままではなく永樂大典所引の元代重編本系統とみられる。時代判定は本文の明記を根拠とし、推定は要確認とする。",
        "excluded_range": st["excluded_range"],
        "fang_crosswalk_summary": crosswalk["summary"],
        "section_facility_candidates_approx": sec_candidates,
        "jingcheng_era_markers": jing_markers,
        "jin_yuan_passages": jin_yuan,
        "tang_subsections_candidates_approx": tang_subsections,
        "tang_liangjing_overlap": {
            "character_ngram": tang_ngram,
            "item_name_overlap": name_overlap,
            "note": "文字n-gramは漢字のみ・OpenCC t2s・句読点除去。B1は張穆校補を含む全文、B2本文のみは〈…〉注を除く。名称重複は、唐抽出の名称（接頭辞除去・異体字正規化を緩和許容）が河南志本文に部分文字列として出現する割合。邸宅官署は抽出名が文脈句断片を含むため過小評価になる（文字n-gramを併記）。",
        },
        "gis_materials": gis,
        "gis_materials_note": "河南志の唐部小節（上陽宮・東都苑・洛漕諸渠等）の施設名候補は機械抽出の概数（要確認）。既存洛陽GISの未配置125件のうち101件（80.8%）で名称が河南志本文に出現し、上陽宮31件・神都苑44件の未配置解消の材料になり得る。ただし既存の確定値・区域4は変更しない。",
    }
    with open(OUT_OVERLAP, "w", encoding="utf-8", newline="\n") as f:
        json.dump(overlap_out, f, ensure_ascii=False, indent=2)

    print("crosswalk:", crosswalk["summary"])
    print("section candidates:", {k: v["candidate_unique_count"] for k, v in sec_candidates.items()})
    print("tang subsections:", {k: v["candidate_unique_count"] for k, v in tang_subsections.items()})
    print("name overlap:", {k: (v["hit"], v["total"], v["rate_pct"]) for k, v in name_overlap.items()})
    print("ngram B1 n8:", tang_ngram["B1_ctext273359_巻五全文"]["n8"])
    print("gis:", gis.get("existing_unplaced_name_in_henanzhi"))


if __name__ == "__main__":
    main()
