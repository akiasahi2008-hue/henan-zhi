# -*- coding: utf-8 -*-
"""Phase 1: 抽出（時代タグ・行ID付き）と GIS対応表（唐レイヤー／北魏レイヤー）。

出力:
  解説/抽出_01_京城門坊街隅古跡.json … 抽出_09_宋城闕古跡.json
  解説/抽出_全体.json
  解説/GIS対応表_唐レイヤー.json
  解説/GIS対応表_北魏レイヤー.json

方針:
- 時代タグ: 周/漢/魏/晉/北魏/隋/唐/五代/宋/金/元。
- 時代判定の一次根拠は本文の明記（「隋有」「唐有」「今」「後唐」「金初仍宋制」「元朝皆如舊制」等）。
  明記が無い場合は部の主時代を仮付与し、note に「要確認」を付す。
- 原文を書き換えない。抽出は機械抽出＋分類の暫定であり、要確認を含む。
- 既存GIS（洛陽伽藍記/map、唐兩京城坊考）は読み取りのみ。
"""
from __future__ import annotations

import collections
import difflib
import json
import os
import re
import sys

import opencc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINE_TABLE = os.path.join(ROOT, "原文", "行対応表.json")
CROSSWALK = os.path.join(ROOT, "原文", "phase0_fang_crosswalk.json")
OUT_DIR = os.path.join(ROOT, "解説")
LUOYANG_MAP = os.path.join(os.path.dirname(ROOT), "洛陽伽藍記", "map", "data")
CC = opencc.OpenCC("t2s")

ERA_TAGS = ["周", "漢", "魏", "晉", "北魏", "隋", "唐", "五代", "宋", "金", "元"]
SECTION_PRIMARY = {
    "京城門坊街隅古跡": "宋",
    "周城古跡": "周",
    "後漢城闕古跡": "漢",
    "魏城闕古跡": "魏",
    "晉城闕古跡": "晉",
    "後魏城闕古跡": "北魏",
    "隋城闕古跡": "隋",
    "唐城闕古跡": "唐",
    "宋城闕古跡": "宋",
}
SECTION_INDEX = {name: i + 1 for i, name in enumerate(SECTION_PRIMARY.keys())}

SUF = "殿門|門樓|城門|宮門|門|殿|宮|觀|寺|院|亭|堂|臺|台|樓|閣|橋|渠|池|園|苑|省|署|監|衛|府|倉|市|坊|廟|壇|學|館|洞|堰|潭|關|城|街|陌|里|局|庫|場|所|宅|祠|驛|潭|陂|溝|堤|津"
PREFIX = re.compile(r"^(?:又北|又南|又東|又西|次東|次西|次南|次北|其東|其西|其南|其北|東面|西面|南面|北面|正中|正南|正北|正東|正西|從南第一|從北第一|從東第一|從西第一|從南|從北|從東|從西|次曰|又曰|曰|為|爲|有|內有|又有|在|於|至|自|當|對|抵|臨|名|號|稱|是|即|凡|其|內|之|而|及|與|旁|門內|殿內|宮內|城內|苑內|坊內|寺內|院內|殿東|殿西|殿南|殿北|宮東|宮西|宮南|宮北|門東|門西|門南|門北|街北|街南|坊南|坊北|橋南|橋西|園北|池北|池中|洲上|[東西南北]有|[東西南北]曰)+")
NUMJUNK = re.compile(r"^[0-9一二三四五六七八九十百千萬兩]+(?:坊|里|門|面|街|所|重|尺|步|丈|頃|區|間|年|月|日|人|家|餘|許|層|級|畝|柱|架|戶|户|亭)$")
FUNC = set("曰為爲有之而及與凡第共云等者也矣焉乎按據稱號謂")
GENERIC = {"城門", "宮城", "皇城", "京城", "都城", "外城", "内城", "東面", "西面", "南面", "北面", "城闕", "宮殿", "南北", "東西", "第一", "第二", "第三", "第四", "第五", "第六", "後宮", "西宮", "東宮", "南宮", "北宮", "故宮", "離宮", "行宮", "外郭", "羅城", "坊市", "街市", "本坊", "此坊", "諸坊", "諸里"}
STOP_NAMES = {"本", "舊", "故", "新", "其", "此", "又有", "內有", "唐有", "隋有", "今有", "今為", "今存", "今廢", "後為", "後改", "本名", "本曰", "亦曰", "又曰", "名曰", "號曰"}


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
    if n in STOP_NAMES or n in GENERIC:
        return False
    if NUMJUNK.match(n):
        return False
    if any(ch in FUNC for ch in n):
        return False
    return re.search("(?:" + SUF + ")$", n) is not None


def top_level_text(text: str) -> str:
    """割り注 〈…〉 を除いた表層テキスト（CBox見出し判定用）。"""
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
    return "".join(out)


def candidates_from_line(text: str):
    names = set()
    # 段落見出し的な語（行頭の短語 + 。/：）
    m = re.match(r"^([^。：，〈]{2,12})(?:。|：)", text)
    if m:
        h = clean_candidate(m.group(1))
        if ok_candidate(h):
            names.add(h)
    # 曰X / 有X
    for m in re.finditer(r"(?:曰|爲|為|有)([\u4e00-\u9fff]{1,7}(?:" + SUF + "))", text):
        n = clean_candidate(m.group(1))
        if ok_candidate(n):
            names.add(n)
    return names


def category_of(name: str, text: str = ""):
    if name.endswith("門") or name.endswith("門樓"):
        return "門"
    if name.endswith(("寺", "觀", "祠")) or ("禪院" in name) or ("尼院" in name) or name.endswith("道院") or name.endswith("寺院"):
        return "寺観"
    if name.endswith(("殿", "宮", "閣", "樓", "臺", "台", "堂", "亭")):
        return "宮殿"
    if name.endswith(("池", "園", "苑", "潭", "陂")):
        return "池園"
    if name.endswith(("橋", "渠", "堰", "堤", "溝", "津", "渡")):
        return "橋渠"
    if name.endswith("院"):
        return "寺観" if any(x in name for x in ("禪", "尼", "寺", "道")) else "宮殿"
    if name.endswith("坊") or name.endswith("里"):
        return "坊"
    if name.endswith(("省", "署", "監", "衛", "府", "倉", "館", "局", "庫", "場", "所", "驛")):
        return "邸宅官署"
    if name.endswith(("廟", "壇", "學")):
        return "邸宅官署"
    if name.endswith("宅"):
        return "邸宅官署"
    return None


def eras_in_text(text: str, section: str):
    """行テキストに現れる明示的な時代マーカーと根拠を返す。"""
    found = []
    checks = [
        ("周", ["周城", "周公", "成周", "王城"]),
        ("漢", ["後漢", "漢"]),
        ("魏", ["曹魏", "魏城"]),
        ("晉", ["晋城", "晉"]),
        ("隋", ["隋有", "隋造", "隋曰", "隋名", "隋築", "隋開", "隋唐", "大業"]),
        ("唐", ["唐有", "唐曰", "唐造", "唐初", "唐時", "武德", "貞觀", "開元", "天寶", "顯慶", "永徽", "長安中"]),
        ("五代", ["五代", "後唐", "梁開平", "梁正明", "晋天福", "晉天福", "漢乾祐", "周廣順", "周顯德", "開平", "同光", "天成", "長興", "清泰", "天福", "開運", "乾祐", "廣順", "顯德"]),
        ("宋", ["宋", "國初", "太祖", "太宗", "真宗", "仁宗", "皇祐", "太平興國", "景德", "景祐", "熙寧", "元豐", "今"]),
        ("金", ["金初", "中京", "金昌", "正大", "正隆", "天眷", "金史"]),
        ("元", ["元朝", "元代"]),
    ]
    for era, pats in checks:
        for p in pats:
            idx = text.find(p)
            if idx >= 0:
                found.append((era, p, idx))
    return found


def era_for_line(text: str, section: str):
    """行の時代（primary）と根拠、era_tags を決める。"""
    primary = SECTION_PRIMARY[section]
    found = eras_in_text(text, section)
    # 明示的な金・元は全部で優先（周城古跡の金昌府記述なども金タグへ）
    if any(e == "元" for e, _, _ in found):
        return "元", ["元"], "元朝の明記"
    if any(e == "金" for e, _, _ in found):
        return "金", ["金"], "金の明記"
    # 宋城闕古跡内の明示的な五代
    if section == "宋城闕古跡" and any(e == "五代" for e, _, _ in found):
        return "五代", ["五代"], "五代（後唐・梁・晉・漢・周等）の明記"
    tags = [primary]
    for e, p, _ in found:
        if e in ERA_TAGS and e not in tags:
            tags.append(e)
    basis = f"部「{section}」の主時代"
    if found:
        basis += "／明記: " + "・".join(sorted(set(p for _, p, _ in found))[:6])
    return primary, tags, basis


# ---------------------------------------------------------------- 坊（120坊）


def extract_fangs(rows, cw):
    line_by_text = {r["line_id"]: r for r in rows}
    result = []
    for r in cw["rows"]:
        name = r["heading_name"]
        lid = None
        for row in rows:
            if row["section"] != "京城門坊街隅古跡":
                continue
            top = top_level_text(row["text"])
            if r["heading_form"] == "CBox" and f"【{name}】" in top:
                lid = row["line_id"]
                break
            if r["heading_form"] != "CBox" and "道術坊" in top and row["text"].startswith("半已西道術坊"):
                lid = row["line_id"]
                break
        if not lid:
            raise RuntimeError("line not found for fang " + name)
        note = "宋代の坊名一覧（京城門坊街隅古跡）の見出し。隋唐期の坊との対応は要確認。"
        if r["prose_status"] != "一致" or r["tang_status"] not in ("一致", "一致（雒→洛の正規化）"):
            note += " 他リストとの異同あり（要確認）。"
        if r["heading_form"] != "CBox":
            note += " CBoxなし（本文プレーン見出し）。"
        result.append({
            "id": f"H{cw['rows'].index(r)+1:04d}F",
            "category": "坊",
            "name": name,
            "era": "宋",
            "era_tags": ["隋", "唐", "宋"],
            "era_basis": "京城門坊街隅古跡「凡一百二十坊」「坊久無榜。皇祐二年、張奎知府事、命布列之」（宋皇祐二年）。坊注に隋有・唐有の記事。",
            "section": "京城門坊街隅古跡",
            "line_ids": [lid],
            "description": f"坊見出し（{r['group']}区分）。冒頭リスト「{r['prose_name'] or 'なし'}」、唐108条目「{r['tang_name'] or 'なし'}」。",
            "confidence": "高",
            "note": note,
            "crosswalk_no": r["no"],
        })
    return result


# ---------------------------------------------------------------- 施設・人物・用語


def extract_section_items(rows, cw):
    all_items = []
    per_section = {}
    # 坊の先取りIDと重複を避ける（同名・同行は1件）
    seen = set()
    for sec in SECTION_PRIMARY.keys():
        sec_rows = [r for r in rows if r["section"] == sec]
        items = []
        idx = 0
        for r in sec_rows:
            if r["kind"] == "h2":
                continue
            lid = r["line_id"]
            text = r["text"]
            top = top_level_text(text)
            names = candidates_from_line(text)
            # CBox見出し（京城）も施設としては抽出しない（坊は別途）。ただし注内の施設は candidates で取れない場合がある
            # 単純に、行内の top-level CBox 内の坊名はスキップ
            cbox_names = set(re.findall(r"【([^】]+)】", top))
            names = {n for n in names if n not in cbox_names}
            for name in sorted(names):
                cat = category_of(name, text)
                if cat is None:
                    continue
                key = (name, lid)
                if key in seen:
                    continue
                seen.add(key)
                era, tags, basis = era_for_line(text, sec)
                # 京城部は明示マーカー優先
                note = ""
                confidence = "中"
                if sec == "京城門坊街隅古跡":
                    # この行での時代マーカーの位置から、名前出現位置に最も近い preceding marker を採用
                    marker_pat = re.compile(r"(隋有|唐有|今)")
                    mm = list(marker_pat.finditer(text))
                    pos = text.find(name)
                    era2, marker = None, None
                    for m in mm:
                        if m.start() <= pos:
                            era2, marker = ("隋" if m.group(1) == "隋有" else "唐" if m.group(1) == "唐有" else "宋"), m.group(1)
                    if era2:
                        era, tags, basis = era2, [era2], f"明記「{marker}」"
                        confidence = "高"
                    else:
                        era, tags, basis = "宋", ["宋"], "部の主時代（明記なし・要確認）"
                        note = "要確認: 行内に「隋有／唐有／今」等の明記なし。部の主時代を仮付与。"
                        confidence = "低"
                elif sec == "宋城闕古跡":
                    if era == "宋" and not any(p in text for p in ("宋", "國初", "太祖", "太宗", "真宗", "仁宗", "皇祐", "太平興國", "景德", "景祐", "熙寧", "元豐")):
                        basis += "（明記なし・要確認）"
                        note = "要確認: 時代の明記が乏しく、部の主時代（宋）を仮付与。"
                        confidence = "低"
                else:
                    if not any(e == era for e, _, _ in eras_in_text(text, sec)):
                        # 部の主時代のみ
                        pass
                idx += 1
                desc = text if len(text) <= 140 else text[:140] + "…"
                items.append({
                    "id": "",
                    "category": cat,
                    "name": name,
                    "era": era,
                    "era_tags": tags,
                    "era_basis": basis,
                    "section": sec,
                    "line_ids": [lid],
                    "description": desc,
                    "confidence": confidence,
                    "note": note,
                })
        # ID付与
        prefix = f"H{SECTION_INDEX[sec]:02d}"
        for i, it in enumerate(items, 1):
            it["id"] = f"{prefix}-{i:04d}"
        per_section[sec] = items
        all_items.extend(items)
    return per_section, all_items


def extract_persons(rows):
    """宅・廟・碑などから人物名を推定抽出（要確認）。"""
    out = []
    stop = {"本", "舊", "故", "其", "此", "又有", "內有", "隋有", "唐有", "今", "後為", "本名", "本曰", "亦曰", "又曰", "名曰", "號曰", "為", "有", "在", "於", "至", "自", "當", "對", "臨", "次", "又", "東", "西", "南", "北", "中", "門", "殿", "宮", "城", "寺", "院", "後", "前", "大", "小", "新", "古", "官", "私", "家", "民", "人", "僧", "道士", "公主", "皇后", "太后", "王", "公", "侯", "將軍", "刺史", "尚書", "中書", "侍中", "僕射", "太守", "尹", "令", "丞", "監", "卿", "使", "節度使", "留守", "宰相", "相", "太子", "皇帝", "帝", "后", "妃", "夫人"}
    seen = set()
    idx = 0
    for r in rows:
        if r["kind"] == "h2":
            continue
        text = r["text"]
        for m in re.finditer(r"([\u4e00-\u9fff]{2,4})(?:宅|家廟|祠堂|墓|碑)", text):
            name = m.group(1)
            if name in stop or any(x in name for x in ("本", "舊", "故", "為", "有", "其", "此", "今", "名曰", "號曰", "賜第", "以宅", "又", "撰", "立", "建", "造", "修", "築", "置", "葬", "卒", "死", "生", "居", "徙", "移", "改", "賜", "拜", "封", "之", "於", "及", "與", "次", "時", "人", "等", "皆", "並", "各", "所", "以", "從", "至", "自", "在", "當", "其")):
                continue
            if name.endswith(("門", "殿", "宮", "城", "寺", "院", "坊", "里", "街", "橋", "渠", "池", "園", "亭", "堂", "臺", "樓", "閣", "省", "署", "監", "衛", "府", "倉", "庫", "局", "館", "學", "廟", "壇")):
                continue
            key = (name, r["line_id"])
            if key in seen:
                continue
            seen.add(key)
            era, tags, basis = era_for_line(text, r["section"])
            if r["section"] == "京城門坊街隅古跡":
                # 近い preceding marker
                pos = m.start()
                marker_pat = re.compile(r"(隋有|唐有|今)")
                era2, marker = None, None
                for mm in marker_pat.finditer(text):
                    if mm.start() <= pos:
                        era2, marker = ("隋" if mm.group(1) == "隋有" else "唐" if mm.group(1) == "唐有" else "宋"), mm.group(1)
                if era2:
                    era, tags, basis = era2, [era2], f"明記「{marker}」"
            idx += 1
            out.append({
                "id": f"HP-{idx:04d}",
                "category": "人物",
                "name": name,
                "era": era,
                "era_tags": tags,
                "era_basis": basis,
                "section": r["section"],
                "line_ids": [r["line_id"]],
                "description": f"宅・廟・碑等の記載からの推定抽出: {text[:100]}",
                "confidence": "低",
                "note": "要確認: 人名の推定抽出（宅主・碑主等）。同一人物の異表記・別人の可能性あり。",
            })
    return out


TERMS = [
    ("羅郭城", ["羅郭城", "羅城"]),
    ("皇城", ["皇城"]),
    ("宮城", ["宮城"]),
    ("紫微城", ["紫微城"]),
    ("神都城", ["神都城", "神都"]),
    ("金城", ["金城"]),
    ("外郭城", ["外郭城", "外郭"]),
    ("坊", ["坊"]),
    ("里", ["里"]),
    ("市", ["市"]),
    ("街", ["街"]),
    ("御道", ["御道"]),
    ("十字街", ["十字街"]),
    ("復道", ["復道"]),
    ("闕", ["闕"]),
    ("天津街", ["天津街", "天門街", "定鼎街", "天街"]),
    ("月陂", ["月陂"]),
    ("漕渠", ["漕渠", "通遠渠"]),
    ("分洛堰", ["分洛堰"]),
    ("九洲池", ["九洲池", "九淵池"]),
    ("魏王池", ["魏王池"]),
    ("新潭", ["新潭"]),
    ("上陽宮", ["上陽宮"]),
    ("神都苑", ["神都苑", "東都苑"]),
    ("元朝", ["元朝"]),
]


def extract_terms(rows):
    out = []
    idx = 0
    for term, pats in TERMS:
        hits = []
        era = None
        basis = None
        secs = []
        for r in rows:
            if r["kind"] == "h2":
                continue
            if any(p in r["text"] for p in pats):
                hits.append(r["line_id"])
                secs.append(r["section"])
                if era is None:
                    era, _, basis = era_for_line(r["text"], r["section"])
        if not hits:
            continue
        idx += 1
        sec_main = collections.Counter(secs).most_common(1)[0][0]
        out.append({
            "id": f"HT-{idx:04d}",
            "category": "用語",
            "name": term,
            "era": era if era in ERA_TAGS else "宋",
            "era_tags": sorted(set([era] + list(SECTION_PRIMARY[s] for s in secs)), key=lambda x: ERA_TAGS.index(x) if x in ERA_TAGS else 99),
            "era_basis": f"主な出現部「{sec_main}」／{basis or '明記要確認'}",
            "section": sec_main,
            "line_ids": hits[:30],
            "description": f"用語「{term}」の出現（全{len(hits)}行、代表行IDを列挙）。",
            "confidence": "中",
            "note": "要確認: 用語の抽出は代表例のみ。全出現は行対応表で確認。",
        })
    return out


# ---------------------------------------------------------------- GIS対応表

def norm_cmp(s: str) -> str:
    s = re.sub(r"（[^）]*）|\([^)]*\)", "", s)
    s = CC.convert(s)
    s = re.sub(r"[^\u4e00-\u9fff]", "", s)
    for a, b in [("雒", "洛"), ("臺", "台"), ("裏", "里"), ("獅", "師"), ("淩", "凌"), ("祗", "祇"), ("悅", "悦"), ("內", "内"), ("剎", "刹")]:
        s = s.replace(a, b)
    return s


def match_name(name, candidates):
    """candidates: list of (index, name)。exact -> (idx, '対応', score); fuzzy >=0.72 -> 推定同定。"""
    n = norm_cmp(name)
    if not n:
        return None
    for i, c in candidates:
        if norm_cmp(c) == n:
            return i, "対応", 1.0
    best = (None, 0.0)
    for i, c in candidates:
        r = difflib.SequenceMatcher(None, n, norm_cmp(c)).ratio()
        if r > best[1]:
            best = (i, r)
    if best[1] >= 0.72:
        return best[0], "推定同定（要確認）", round(best[1], 3)
    return None


def build_gis(rows, all_items, cw):
    # 既存 唐レイヤー
    tang = json.load(open(os.path.join(LUOYANG_MAP, "tang.json"), encoding="utf-8"))
    tf = json.load(open(os.path.join(LUOYANG_MAP, "tang_facilities.json"), encoding="utf-8"))
    tang_fangs = tang["fangs"]
    facs = tf["facilities"]
    unplaced = tf["unplaced"]

    # 坊の対応（crosswalkベース）
    fang_matches = []
    for r in cw["rows"]:
        st = r["tang_status"]
        if st.startswith("一致"):
            status = "対応"
            conf = "高"
        elif st == "表記異同（要確認）":
            status = "推定同定（要確認）"
            conf = "中"
        else:
            status = "未収録"
            conf = "低"
        idx = (r["tang_index"] - 1) if r.get("tang_index") else None
        gis_name = tang_fangs[idx]["name"] if idx is not None and 0 <= idx < len(tang_fangs) else ""
        gis_id = tang_fangs[idx]["id"] if idx is not None and 0 <= idx < len(tang_fangs) else ""
        fang_matches.append({
            "henanzhi_no": r["no"],
            "henanzhi_name": r["heading_name"],
            "line_id": next((row["line_id"] for row in rows if row["section"] == "京城門坊街隅古跡" and (f"【{r['heading_name']}】" in top_level_text(row["text"]) or (r["heading_name"] == "道術坊" and "道術坊" in top_level_text(row["text"]) and row["text"].startswith("半已西道術坊")))), ""),
            "gis_id": gis_id,
            "gis_name": gis_name,
            "status": status,
            "confidence": conf,
            "note": r["tang_note"] or "唐レイヤー108条目と一致（表記正規化後）。",
        })
    fang_summary = collections.Counter(x["status"] for x in fang_matches)

    # 施設の対応: 抽出した唐時代の施設（category in 寺観/邸宅官署/宮殿/門/池園/橋渠） vs 既存541
    tang_items = [x for x in all_items if x["section"] == "唐城闕古跡" and x["category"] in ("寺観", "邸宅官署", "宮殿", "門", "池園", "橋渠")]
    # 重複名は代表にまとめる
    by_name = collections.OrderedDict()
    for it in tang_items:
        key = norm_cmp(it["name"])
        if not key:
            continue
        if key not in by_name:
            by_name[key] = {"name": it["name"], "line_ids": list(it["line_ids"]), "category": it["category"], "items": [it["id"]]}
        else:
            by_name[key]["line_ids"] = sorted(set(by_name[key]["line_ids"] + it["line_ids"]))
            by_name[key]["items"].append(it["id"])
    fac_candidates = [(i, f["name"]) for i, f in enumerate(facs)]
    facility_matches = []
    for key, blk in by_name.items():
        m = match_name(blk["name"], fac_candidates)
        if m is None:
            status, conf, gis_id, gis_name, score = "未収録", "低", "", "", None
            note = "既存唐レイヤー541施設に該当なし。追加材料（要確認）。"
        else:
            i, status, score = m
            f = facs[i]
            gis_id, gis_name = f["id"], f["name"]
            conf = "高" if status == "対応" else "中"
            note = f"既存施設 {gis_id}「{gis_name}」（status={f['status']}, kind={f['kind']}）と{status}。類似度={score}。"
            if status == "推定同定（要確認）":
                note += " 要確認。"
        facility_matches.append({
            "henanzhi_name": blk["name"],
            "category": blk["category"],
            "line_ids": blk["line_ids"],
            "item_ids": blk["items"],
            "gis_id": gis_id,
            "gis_name": gis_name,
            "status": status,
            "confidence": conf,
            "similarity": score,
            "note": note,
        })
    fac_summary = collections.Counter(x["status"] for x in facility_matches)

    # 既存541のうち河南志本文（唐部）に名称出現
    tang_text = "\n".join(r["text"] for r in rows if r["section"] == "唐城闕古跡")
    tang_norm_text = norm_cmp(tang_text)
    all_text = "\n".join(r["text"] for r in rows)
    all_norm_text = norm_cmp(all_text)
    def in_henanzhi(name):
        n = norm_cmp(name)
        return bool(n and n in tang_norm_text)
    def in_henanzhi_all(name):
        n = norm_cmp(name)
        return bool(n and n in all_norm_text)
    existing_support = {
        "total": len(facs),
        "name_in_henanzhi_tang_section": sum(1 for f in facs if in_henanzhi(f["name"])),
        "unplaced": len(unplaced),
        "unplaced_name_in_henanzhi_tang_section": sum(1 for f in unplaced if in_henanzhi(f["name"])),
        "placed": tf["summary"]["placed"],
        "name_in_henanzhi_all_sections": sum(1 for f in facs if in_henanzhi_all(f["name"])),
        "unplaced_name_in_henanzhi_all_sections": sum(1 for f in unplaced if in_henanzhi_all(f["name"])),
    }
    tang_gis = {
        "title": "河南志 → 洛陽ミクロGIS 唐レイヤー対応表（Phase 1）",
        "target_gis": "../洛陽伽藍記/map/data/tang.json（坊108）・tang_facilities.json（施設541）",
        "note": "対応＝表記正規化後の完全一致、推定同定（要確認）＝異表記・OCR等で類似度0.72以上、未収録＝既存GISに該当なし。既存GISは読み取りのみで変更しない。逸脱・確定値変更は行っていない。",
        "fang_summary": {"total": len(fang_matches), **dict(fang_summary)},
        "facility_summary": {"total": len(facility_matches), **dict(fac_summary)},
        "tang_only_in_gis": [f["name"] for f in tang_fangs if f["name"] not in {x["gis_name"] for x in fang_matches if x["gis_name"]}],
        "existing_support": existing_support,
        "fang_matches": fang_matches,
        "facility_matches": facility_matches,
    }
    with open(os.path.join(OUT_DIR, "GIS対応表_唐レイヤー.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(tang_gis, f, ensure_ascii=False, indent=2)

    # 北魏レイヤー
    bf = json.load(open(os.path.join(LUOYANG_MAP, "fang.json"), encoding="utf-8"))
    bp = json.load(open(os.path.join(LUOYANG_MAP, "places.json"), encoding="utf-8"))
    bei_fangs = bf["fang"]
    bei_places = bp["places"]
    bei_items = [x for x in all_items if x["section"] == "後魏城闕古跡" and x["category"] in ("坊", "寺観", "宮殿", "門", "池園", "橋渠", "邸宅官署")]
    bei_by_name = collections.OrderedDict()
    for it in bei_items:
        key = norm_cmp(it["name"])
        if not key:
            continue
        if key not in bei_by_name:
            bei_by_name[key] = {"name": it["name"], "line_ids": list(it["line_ids"]), "category": it["category"], "items": [it["id"]]}
        else:
            bei_by_name[key]["line_ids"] = sorted(set(bei_by_name[key]["line_ids"] + it["line_ids"]))
            bei_by_name[key]["items"].append(it["id"])
    bei_fang_matches = []
    bei_place_matches = []
    fang_cands = [(i, f["name"]) for i, f in enumerate(bei_fangs)]
    place_cands = [(i, p["name"]) for i, p in enumerate(bei_places)]
    for key, blk in bei_by_name.items():
        is_fang = blk["category"] == "坊"
        cands = fang_cands if is_fang else place_cands
        arr = bei_fangs if is_fang else bei_places
        m = match_name(blk["name"], cands)
        if m is None:
            status, conf, gis_id, gis_name, score = "未収録", "低", "", "", None
            note = "既存北魏レイヤー（洛陽伽藍記GIS）に該当なし。要確認。"
        else:
            i, status, score = m
            g = arr[i]
            gis_id, gis_name = g["id"], g["name"]
            conf = "高" if status == "対応" else "中"
            note = f"既存{gis_id}「{gis_name}」と{status}（類似度={score}）。時代は北魏で共通するが、記載・位置の同定は要確認。"
        rec = {
            "henanzhi_name": blk["name"],
            "category": blk["category"],
            "line_ids": blk["line_ids"],
            "item_ids": blk["items"],
            "gis_id": gis_id,
            "gis_name": gis_name,
            "status": status,
            "confidence": conf,
            "similarity": score,
            "note": note,
        }
        (bei_fang_matches if is_fang else bei_place_matches).append(rec)

    bei_text = "\n".join(r["text"] for r in rows if r["section"] == "後魏城闕古跡")
    bei_norm_text = norm_cmp(bei_text)
    def in_bei(name):
        n = norm_cmp(name)
        return bool(n and n in bei_norm_text)
    bei_gis = {
        "title": "河南志（後魏城闕古跡） → 洛陽伽藍記GIS 北魏レイヤー対応表（Phase 1）",
        "target_gis": "../洛陽伽藍記/map/data/fang.json（里坊45）・places.json（施設180）",
        "note": "後魏城闕古跡の抽出項目（里・坊・寺観・宮殿・門・池園・橋渠・邸宅官署）と既存北魏レイヤーを突合。対応＝正規化完全一致、推定同定（要確認）＝類似度0.72以上、未収録＝既存GISに該当なし。既存GISは読み取りのみ。",
        "fang_summary": {"total": len(bei_fang_matches), **dict(collections.Counter(x["status"] for x in bei_fang_matches))},
        "place_summary": {"total": len(bei_place_matches), **dict(collections.Counter(x["status"] for x in bei_place_matches))},
        "existing_support": {
            "fang_total": len(bei_fangs),
            "fang_name_in_henanzhi_beiwei_section": sum(1 for f in bei_fangs if in_bei(f["name"])),
            "place_total": len(bei_places),
            "place_name_in_henanzhi_beiwei_section": sum(1 for p in bei_places if in_bei(p["name"])),
        },
        "fang_matches": bei_fang_matches,
        "place_matches": bei_place_matches,
    }
    with open(os.path.join(OUT_DIR, "GIS対応表_北魏レイヤー.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(bei_gis, f, ensure_ascii=False, indent=2)
    return tang_gis, bei_gis


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    data = json.load(open(LINE_TABLE, encoding="utf-8"))
    rows = data["rows"]
    cw = json.load(open(CROSSWALK, encoding="utf-8"))
    fangs = extract_fangs(rows, cw)
    per_section, all_items = extract_section_items(rows, cw)
    # 京城部の施設IDを振り直す前に、坊は別ファイル扱いにする
    persons = extract_persons(rows)
    terms = extract_terms(rows)

    # セクション別JSON（施設＋人物＋用語を各sectionへ）
    summary_by_sec = []
    for sec in SECTION_PRIMARY.keys():
        items = list(per_section[sec])
        if sec == "京城門坊街隅古跡":
            items = fangs + items
        items += [p for p in persons if p["section"] == sec]
        items += [t for t in terms if t["section"] == sec]
        # カテゴリ別集計
        cc = collections.Counter(x["category"] for x in items)
        ec = collections.Counter(x["era"] for x in items)
        out = {
            "title": f"河南志 抽出（{sec}）",
            "section": sec,
            "count": len(items),
            "by_category": dict(cc),
            "by_era": dict(ec),
            "items": items,
        }
        fn = f"抽出_{SECTION_INDEX[sec]:02d}_{sec}.json"
        with open(os.path.join(OUT_DIR, fn), "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        summary_by_sec.append({"section": sec, "file": fn, "count": len(items), "by_category": dict(cc), "by_era": dict(ec)})

    # 全体
    all_flat = []
    for s in summary_by_sec:
        d = json.load(open(os.path.join(OUT_DIR, s["file"]), encoding="utf-8"))
        all_flat.extend(d["items"])
    cat_all = collections.Counter(x["category"] for x in all_flat)
    era_all = collections.Counter(x["era"] for x in all_flat)
    whole = {
        "title": "河南志 抽出_全体（Phase 1）",
        "count": len(all_flat),
        "by_category": dict(cat_all),
        "by_era": dict(era_all),
        "sections": summary_by_sec,
        "note": "機械抽出＋分類の暫定。時代タグは本文の明記（隋有／唐有／今／後唐／金初仍宋制／元朝皆如舊制 等）を一次根拠とし、明記なき推定は要確認。坊120は京城門坊街隅古跡の見出し。",
    }
    with open(os.path.join(OUT_DIR, "抽出_全体.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(whole, f, ensure_ascii=False, indent=2)

    tang_gis, bei_gis = build_gis(rows, all_flat, cw)
    print("extracted total", len(all_flat), "by_category", dict(cat_all), "by_era", dict(era_all))
    for s in summary_by_sec:
        print(" ", s["section"], s["count"], s["by_category"])
    print("tang gis fang", tang_gis["fang_summary"], "facility", tang_gis["facility_summary"], "existing", tang_gis["existing_support"])
    print("bei gis fang", bei_gis["fang_summary"], "place", bei_gis["place_summary"], "existing", bei_gis["existing_support"])


if __name__ == "__main__":
    main()
