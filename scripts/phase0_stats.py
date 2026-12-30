# -*- coding: utf-8 -*-
"""河南志 候補A（Wikisource）整形原文の規模・欠字・割り注統計（Phase 0）。

入力: 原文/候補A_Wikisource/raw/…（生wikitext）と 整形原文_構造.json
出力: 原文/phase0_metrics.json
     原文/phase0_lacuna_audit.json

「文字数」は空白・改行を除いた文字数（挿入マーカー 〈〉【】 は除く）。
割り注は 〈…〉 内（入れ子含む）の文字を本文と分けて集計する。
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import phase0_build_source as p  # noqa: E402

CAND_DIR = os.path.join(ROOT, "原文", "候補A_Wikisource")
RAW_META = os.path.join(CAND_DIR, "raw", "source_meta.json")
STRUCT = os.path.join(CAND_DIR, "整形原文_構造.json")
OUT_METRICS = os.path.join(ROOT, "原文", "phase0_metrics.json")
OUT_LACUNA = os.path.join(ROOT, "原文", "phase0_lacuna_audit.json")

CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003134f]")

# 通常語の「口」（欠字ではないもの）。文脈で判定する。
ORDINARY_KOU_PATTERNS = [
    (r"百餘口", "銀甕百餘口（助数詞）"),
    (r"石瀉口", "石瀉口（地名・施設名）"),
    (r"洛口", "洛口（地名）"),
    (r"瀉口磑坊", "瀉口磑坊（施設名）"),
    (r"缺口(?=口在□)", "城牆缺口（通常語。直後の口は欠字）"),
]
# 欠字か通常語か判断が分かれる「口」（要確認）
UNCERTAIN_KOU_PATTERNS = [
    (r"以繢玉石為口", "以繢玉石為口（欠字の可能性・要確認）"),
    (r"院口西南開三門", "院口西南開三門（欠字の可能性・要確認）"),
    (r"寫口渠", "寫口渠（渠名の一部か欠字か要確認）"),
]


def strip_markers(text: str) -> str:
    return text.replace("〈", "").replace("〉", "").replace("【", "").replace("】", "")


def flatten(sec):
    """section -> 段落テキストのリスト（headingは除く）"""
    return [b for b in sec["blocks"] if b["type"] == "paragraph"]


def note_stats(text: str):
    """挿入マーカー〈〉を手掛かりに割り注数・割り注文字数を得る（入れ子対応）。"""
    depth = 0
    markers = 0
    nested = 0
    note_chars = 0
    for ch in text:
        if ch == "〈":
            depth += 1
            markers += 1
            if depth > 1:
                nested += 1
        elif ch == "〉":
            if depth > 0:
                depth -= 1
            else:
                raise ValueError("unmatched 〉")
        else:
            if depth > 0:
                note_chars += 1
    if depth != 0:
        raise ValueError("unmatched 〈")
    return markers, nested, note_chars


def classify_lacuna(paras):
    """段落群から □ / 口 の欠字・通常語・要確認を分類。

    返り値: (summary, spans)
    spans は整形原文上の [口□]+ 連続ごとの分類。
    """
    text = "\n".join(paras)
    # 通常語・要確認の「口」位置（整形原文上のインデックス）
    ordinary_pos = {}
    uncertain_pos = {}
    for pat, desc in ORDINARY_KOU_PATTERNS:
        for m in re.finditer(pat, text):
            # パターン内の「口」の位置
            for k, ch in enumerate(m.group(0)):
                if ch == "口":
                    ordinary_pos[m.start() + k] = desc
    for pat, desc in UNCERTAIN_KOU_PATTERNS:
        for m in re.finditer(pat, text):
            for k, ch in enumerate(m.group(0)):
                if ch == "口":
                    uncertain_pos[m.start() + k] = desc

    spans = []
    deficits_box = 0
    deficits_kou = 0
    ordinary = 0
    uncertain = 0
    for m in re.finditer(r"[口□]+", text):
        kinds = []
        for off, ch in enumerate(m.group(0)):
            pos = m.start() + off
            if ch == "□":
                kinds.append("box_lacuna")
                deficits_box += 1
            else:
                if pos in ordinary_pos:
                    kinds.append("ordinary")
                    ordinary += 1
                elif pos in uncertain_pos:
                    kinds.append("uncertain")
                    uncertain += 1
                else:
                    kinds.append("kou_lacuna")
                    deficits_kou += 1
        # 前後の文脈（整形原文上）
        ctx = text[max(0, m.start() - 14): m.end() + 14].replace("\n", " ")
        if all(k == "ordinary" for k in kinds):
            klass = "通常語"
        elif all(k in ("box_lacuna", "kou_lacuna") for k in kinds):
            klass = "欠字"
        elif any(k in ("uncertain",) for k in kinds):
            klass = "要確認"
        else:
            klass = "混在（通常語＋欠字）"
        spans.append({
            "index": m.start(),
            "marker": m.group(0),
            "length": len(m.group(0)),
            "classification": klass,
            "kinds": kinds,
            "context": ctx,
        })
    summary = {
        "box_marker_count": text.count("□"),
        "kou_char_count": text.count("口"),
        "deficit_box": deficits_box,
        "deficit_kou": deficits_kou,
        "deficit_total_confirmed": deficits_box + deficits_kou,
        "ordinary_kou": ordinary,
        "uncertain_kou": uncertain,
        "spans_total": len(spans),
    }
    return summary, spans


def section_stats(sec):
    paras = [b["text"] for b in flatten(sec)]
    joined = "\n".join(paras)
    plain = strip_markers(joined)
    no_ws = re.sub(r"\s", "", plain)
    markers, nested, note_chars = note_stats(joined)
    lac_sum, _ = classify_lacuna(paras)
    return {
        "title": sec["title"],
        "paragraphs": len(paras),
        "subheadings": [b["text"] for b in sec["blocks"] if b["type"] == "heading"],
        "indented_summary_lines": sum(1 for b in sec["blocks"] if b.get("indented")),
        "chars_excl_ws_excl_markers": len(no_ws),
        "chars_excl_notes": len(re.sub(r"\s", "", strip_markers(joined))) - note_chars,
        "cjk_chars_incl_notes": len(CJK_RE.findall(plain)),
        "notes_markers": markers,
        "notes_nested": nested,
        "note_chars": note_chars,
        "cbox_markers": joined.count("【"),
        "editor_notes_編者按": joined.count("編者按"),
        "lacuna": lac_sum,
    }


def main():
    meta = json.load(open(RAW_META, encoding="utf-8"))
    raw = open(os.path.join(CAND_DIR, "raw", meta["raw_file"]), encoding="utf-8").read()
    blocks, conv = p.parse_blocks(raw)
    sections = p.split_sections(blocks)
    assert len(sections) == 11

    main_secs = sections[:9]
    app_a = sections[9]
    app_b = sections[10]

    per_main = [section_stats(s) for s in main_secs]
    app_a_stats = section_stats(app_a)
    app_b_stats = section_stats(app_b)

    # 本文全体の欠字監査
    all_main_paras = [b["text"] for s in main_secs for b in flatten(s)]
    main_lac_sum, main_spans = classify_lacuna(all_main_paras)

    def sum_key(lst, key):
        return sum(x[key] for x in lst)

    main_tot = {
        "sections": len(per_main),
        "paragraphs": sum_key(per_main, "paragraphs"),
        "chars_excl_ws_excl_markers": sum_key(per_main, "chars_excl_ws_excl_markers"),
        "chars_excl_notes": sum_key(per_main, "chars_excl_notes"),
        "cjk_chars_incl_notes": sum_key(per_main, "cjk_chars_incl_notes"),
        "notes_markers": sum_key(per_main, "notes_markers"),
        "notes_nested": sum_key(per_main, "notes_nested"),
        "note_chars": sum_key(per_main, "note_chars"),
        "cbox_markers": sum_key(per_main, "cbox_markers"),
        "indented_summary_lines": sum_key(per_main, "indented_summary_lines"),
        "editor_notes_編者按": sum_key(per_main, "editor_notes_編者按"),
        "lacuna": {
            "box_marker_count": sum(x["lacuna"]["box_marker_count"] for x in per_main),
            "kou_char_count": sum(x["lacuna"]["kou_char_count"] for x in per_main),
            "deficit_box": main_lac_sum["deficit_box"],
            "deficit_kou": main_lac_sum["deficit_kou"],
            "deficit_total_confirmed": main_lac_sum["deficit_total_confirmed"],
            "ordinary_kou": main_lac_sum["ordinary_kou"],
            "uncertain_kou": main_lac_sum["uncertain_kou"],
            "spans_total": main_lac_sum["spans_total"],
        },
    }

    # 構造JSONの数値と突合
    st = json.load(open(STRUCT, encoding="utf-8"))
    assert st["counts"]["notes_markers"] == main_tot["notes_markers"] + app_a_stats["notes_markers"] + app_b_stats["notes_markers"]
    assert st["counts"]["cbox"] == main_tot["cbox_markers"] + app_a_stats["cbox_markers"] + app_b_stats["cbox_markers"]

    out = {
        "source": {
            "candidate": "候補A Wikisource",
            "page_url": meta["page_url"],
            "revid": meta["revid"],
            "rev_timestamp": meta["rev_timestamp"],
            "raw_sha256": meta["wikitext_sha256"],
        },
        "methodology": {
            "chars_excl_ws_excl_markers": "空白・改行と、整形時に挿入した 〈〉【】 を除いた文字数（句読点・割り注本文を含む）。",
            "chars_excl_notes": "上記から割り注（〈…〉内、入れ子含む）の文字を除いた文字数。",
            "cjk_chars_incl_notes": "CJK統合漢字・拡張A・互換・拡張B以降の漢字文字数（割り注含む）。",
            "paragraphs": "空行区切りの段落数（見出し行は含まない）。Wikisource生wikitextの非空行に対応。",
            "notes_markers": "{{*|…}} 割り注の数（入れ子も1件ずつ数える）。整形原文の 〈 の数と一致。",
            "lacuna": "欠字は □ と 口 の両方で表記される。□ はすべて欠字。口 は文脈判定で通常語・要確認を除外し、残りを欠字とした（内訳は phase0_lacuna_audit.json）。",
            "editor_notes_編者按": "Wikisource本文・圖說に含まれる「編者按」注記の件数。",
        },
        "main": {
            "note": "元河南志の志文に相当する9部（京城門坊街隅古跡〜宋城闕古跡）。",
            "totals": main_tot,
            "sections": per_main,
        },
        "excluded_range": st["excluded_range"],
        "excluded_reference_a": {
            "note": "除外範囲1: 《永樂大典》卷九五六一引元《河南志》的古代洛陽圖十四幅（作銘（夏鼐）《考古學報》1959年第2期）。現代の記事であり、和訳対象・一次史料から除外。権利留意。",
            "stats": app_a_stats,
        },
        "excluded_reference_b": {
            "note": "除外範囲2: ◎古代洛陽圖十四幅的圖說（1959年論文の一部。清人撰の圖說に1959年刊行時の編者按付き）。和訳対象・一次史料から除外。",
            "stats": app_b_stats,
        },
        "markup_anomalies": conv.anomalies,
    }
    with open(OUT_METRICS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    audit = {
        "source": out["source"],
        "rules": {
            "confirmed_deficit": "□ 全件 + 口 のうち通常語・要確認以外",
            "ordinary_kou_patterns": [p[0] for p in ORDINARY_KOU_PATTERNS],
            "uncertain_kou_patterns": [p[0] for p in UNCERTAIN_KOU_PATTERNS],
        },
        "summary": main_lac_sum,
        "spans": main_spans,
    }
    with open(OUT_LACUNA, "w", encoding="utf-8", newline="\n") as f:
        json.dump(audit, f, ensure_ascii=False, indent=2)

    print("main totals:", {k: main_tot[k] for k in ("sections", "paragraphs", "chars_excl_ws_excl_markers", "chars_excl_notes", "cjk_chars_incl_notes", "notes_markers", "note_chars", "cbox_markers")})
    print("lacuna:", main_tot["lacuna"])
    print("appendix_a:", app_a_stats["paragraphs"], app_a_stats["chars_excl_ws_excl_markers"], app_a_stats["notes_markers"])
    print("appendix_b:", app_b_stats["paragraphs"], app_b_stats["chars_excl_ws_excl_markers"], app_b_stats["notes_markers"])


if __name__ == "__main__":
    main()
