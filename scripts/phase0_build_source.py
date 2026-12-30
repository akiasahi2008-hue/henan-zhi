# -*- coding: utf-8 -*-
"""Wikisource「河南志」生wikitextから整形原文（暫定）を生成する（Phase 0）。

方針:
- 候補A（Wikisource rev 2631972）の生wikitextは無改変のまま raw/ に保持し、そこから機械的に整形する。
- 原文の文字・異体字・欠字（□/口）・誤記らしき箇所は**置換・補訂しない**。
- 除去するのは MediaWiki のマークアップのみ:
  - {{Header|...}}（書誌情報）, {{元朝作品}}（ライセンス表示テンプレート）
  - 見出し記号 == / ===, 太字 ''', <small>, 内部リンク [[...]], 文字変換保護 -{...}-
  - {{*|...}} 割り注 → 〈...〉 で囲む（原文文字は保持、入れ子も保持）
  - {{CBox|...}} 坊名枠 → 【...】
  - {{YL|...}} 年号リンク → 表示文字のみ
- 本文（元河南志 志文に相当する9部）と、附録A（1959年考古學報記事）、附録B（圖說14幅）を別ファイルに分ける。
- 出力:
  - 河南志_本文_整形原文.txt
  - 河南志_附録A_圖十四幅記事.txt
  - 河南志_附録B_圖說.txt
  - 整形原文_構造.json
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAND_DIR = os.path.join(ROOT, "原文", "候補A_Wikisource")
RAW_META = os.path.join(CAND_DIR, "raw", "source_meta.json")

INSERTED_MARKERS = set("〈〉【】")
LACUNA_CHARS = "□口"


def find_matching(s: str, i: int) -> int:
    """s[i:i+2]=='{{' のとき、対応する '}}' の直後の位置を返す。"""
    depth = 0
    j = i
    while j < len(s) - 1:
        two = s[j:j + 2]
        if two == "{{":
            depth += 1
            j += 2
            continue
        if two == "}}":
            depth -= 1
            j += 2
            if depth == 0:
                return j
            continue
        j += 1
    raise ValueError(f"unmatched template at {i}")


def split_args(inner: str):
    """テンプレート内側をトップレベルの | で分割（入れ子 {{}} を考慮）。"""
    parts, cur, depth, k = [], [], 0, 0
    while k < len(inner):
        two = inner[k:k + 2]
        if two == "{{":
            depth += 1
            cur.append("{{")
            k += 2
            continue
        if two == "}}":
            depth -= 1
            cur.append("}}")
            k += 2
            continue
        ch = inner[k]
        if ch == "|" and depth == 0:
            parts.append("".join(cur))
            cur = []
            k += 1
            continue
        cur.append(ch)
        k += 1
    parts.append("".join(cur))
    return parts


class Converter:
    def __init__(self, keep_markers: bool = True):
        self.keep_markers = keep_markers
        self.notes = []          # 割り注本文（入れ子含む）
        self.note_depths = []
        self.cbox = []           # CBox の中身
        self.yl = []             # YL の表示文字
        self.unknown_templates = []
        self.depth = 0
        self.line_no = 0
        self.anomalies = []      # wikiマークアップの破損（文字は保持し、記録のみ）

    def _note(self, body_raw: str, unclosed: bool = False):
        self.depth += 1
        body = self.convert(body_raw)
        self.depth -= 1
        self.notes.append(body)
        self.note_depths.append(self.depth + 1)
        if unclosed:
            self.anomalies.append({
                "line_no": self.line_no,
                "kind": "unclosed_note_template",
                "detail": "{{*| の閉じ }} が行内に無いため、行末で閉じた（文字は保持）。",
                "source_line": body_raw[:120],
            })
        return ("〈" + body + "〉") if self.keep_markers else body

    def convert(self, s: str) -> str:
        out, i = [], 0
        while i < len(s):
            two = s[i:i + 2]
            if two == "{{":
                try:
                    j = find_matching(s, i)
                except ValueError:
                    # Wikisource 生wikitextの破損（閉じ }} 欠落）。{{*| のみ行末閉じとして許容する。
                    inner = s[i + 2:]
                    parts = split_args(inner)
                    name = parts[0].strip()
                    if name == "*":
                        body_raw = "|".join(parts[1:])
                        out.append(self._note(body_raw, unclosed=True))
                        i = len(s)
                        continue
                    raise
                inner = s[i + 2:j - 2]
                parts = split_args(inner)
                name = parts[0].strip()
                if name == "*":
                    body_raw = "|".join(parts[1:])
                    out.append(self._note(body_raw))
                elif name == "YL":
                    body = self.convert(parts[1] if len(parts) > 1 else "")
                    self.yl.append(body)
                    out.append(body)
                elif name == "CBox":
                    body = self.convert(parts[1] if len(parts) > 1 else "")
                    self.cbox.append(body)
                    out.append("【" + body + "】" if self.keep_markers else body)
                elif name == "!":
                    out.append("|")
                else:
                    self.unknown_templates.append(name)
                    body = "|".join(parts[1:])
                    out.append(self.convert(body))
                i = j
                continue
            if two == "}}":
                # 対応する {{ が無い余分な閉じ括弧。マークアップとして除去し記録する。
                self.anomalies.append({
                    "line_no": self.line_no,
                    "kind": "stray_closing_braces",
                    "detail": "対応する {{ が無い }} を除去した（文字は保持）。",
                    "source_line": s[max(0, i - 80): i + 2],
                })
                i += 2
                continue
            if s.startswith("-{", i):
                j = s.find("}-", i)
                if j < 0:
                    raise ValueError("unmatched -{ at %d" % i)
                out.append(self.convert(s[i + 2:j]))
                i = j + 2
                continue
            if s.startswith("'''", i):
                i += 3
                continue
            if two == "[[":
                j = s.find("]]", i)
                if j < 0:
                    raise ValueError("unmatched [[ at %d" % i)
                inner = s[i + 2:j]
                out.append(self.convert(inner.split("|")[-1]))
                i = j + 2
                continue
            if s.startswith("<small>", i):
                i += len("<small>")
                continue
            if s.startswith("</small>", i):
                i += len("</small>")
                continue
            out.append(s[i])
            i += 1
        return "".join(out)


def parse_blocks(wikitext: str, keep_markers: bool = True):
    """wikitext -> blocks（heading / paragraph）。

    行番号は生wikitextの1始まり行番号。Header行・ライセンステンプレート行は
    書誌情報なので読み飛ばす（マークアップのみ除去、本文文字は保持）。
    """
    conv = Converter(keep_markers=keep_markers)
    blocks = []
    for line_no, raw_line in enumerate(wikitext.split("\n"), 1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("{{Header") or line == "{{元朝作品}}":
            continue
        conv.line_no = line_no
        m = re.match(r"^(={2,6})\s*(.*?)\s*\1$", line)
        if m:
            level = len(m.group(1))
            title = m.group(2)
            title_txt = conv.convert(title)
            blocks.append({"type": "heading", "level": level, "text": title_txt})
            continue
        indent = False
        if line.startswith(":"):
            indent = True
            line = line[1:].strip()
        txt = conv.convert(line)
        blocks.append({"type": "paragraph", "text": txt, "indented": indent, "line_no": line_no})
    return blocks, conv


def join_blocks(blocks):
    lines = []
    for b in blocks:
        if b["type"] == "heading":
            lines.append("#" * (b["level"] - 1) + " " + b["text"])
        else:
            lines.append(b["text"])
    return "\n\n".join(lines) + "\n"


def split_sections(blocks):
    """level2 見出しごとに分割。"""
    sections = []
    cur = None
    for b in blocks:
        if b["type"] == "heading" and b["level"] == 2:
            cur = {"title": b["text"], "level": 2, "blocks": []}
            sections.append(cur)
        else:
            if cur is None:
                cur = {"title": "(見出し前)", "level": 0, "blocks": []}
                sections.append(cur)
            cur["blocks"].append(b)
    return sections


def strip_markers(s: str) -> str:
    return "".join(ch for ch in s if ch not in INSERTED_MARKERS)


def main():
    meta = json.load(open(RAW_META, encoding="utf-8"))
    raw_path = os.path.join(CAND_DIR, "raw", meta["raw_file"])
    raw = open(raw_path, encoding="utf-8").read()
    raw_sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if raw_sha != meta["wikitext_sha256"]:
        raise SystemExit("raw wikitext の sha256 が source_meta.json と一致しない")

    blocks, conv = parse_blocks(raw, keep_markers=True)
    blocks_plain, conv_plain = parse_blocks(raw, keep_markers=False)
    if conv.unknown_templates or conv_plain.unknown_templates:
        raise SystemExit("未対応テンプレート: %r" % (conv.unknown_templates or conv_plain.unknown_templates))

    # 文字保存の検証: マーカー付き出力から挿入マーカーを除いた文字列 == マーカー無し出力
    a = "\n".join(strip_markers(join_blocks(blocks)).split())
    b = "\n".join(join_blocks(blocks_plain).split())
    if a != b:
        # 差分位置を報告
        for k, (x, y) in enumerate(zip(a, b)):
            if x != y:
                raise SystemExit("文字保存検証に失敗: pos %d %r != %r" % (k, a[k:k + 30], b[k:k + 30]))
        raise SystemExit("文字保存検証に失敗: 長さ %d != %d" % (len(a), len(b)))

    # 主要な残存マークアップが無いこと
    joined = join_blocks(blocks)
    leftovers = {}
    for pat in ["{{", "}}", "[[", "]]", "'''", "-{", "}-", "<small>", "</small>"]:
        n = joined.count(pat)
        if n:
            leftovers[pat] = n
    if leftovers:
        raise SystemExit("マークアップ残存: %r" % leftovers)

    sections = split_sections(blocks)
    # 9部（本文） + 附録A（記事1部） + 附録B（圖說1部＋14節）
    if len(sections) != 11:
        raise SystemExit("level2 見出しが 11 個ではない: %d" % len(sections))

    main_sections = sections[:9]
    appendix_a = sections[9]
    appendix_b = sections[10]

    out_main = os.path.join(CAND_DIR, "河南志_本文_整形原文.txt")
    excl_dir = os.path.join(CAND_DIR, "除外_参考_考古學報1959")
    os.makedirs(excl_dir, exist_ok=True)
    out_a = os.path.join(excl_dir, "除外_考古學報1959_圖十四幅記事.txt")
    out_b = os.path.join(excl_dir, "除外_考古學報1959_圖說14幅.txt")
    with open(out_main, "w", encoding="utf-8", newline="\n") as f:
        f.write(join_blocks([b for sec in main_sections for b in ([{"type": "heading", "level": 2, "text": sec["title"]}] + sec["blocks"])]))
    with open(out_a, "w", encoding="utf-8", newline="\n") as f:
        f.write(join_blocks([{"type": "heading", "level": 2, "text": appendix_a["title"]}] + appendix_a["blocks"]))
    with open(out_b, "w", encoding="utf-8", newline="\n") as f:
        f.write(join_blocks([{"type": "heading", "level": 2, "text": appendix_b["title"]}] + appendix_b["blocks"]))
    # 旧ファイル名（附録A/B）が残っていれば削除（再実行時の整理）
    for old in ["河南志_附録A_圖十四幅記事.txt", "河南志_附録B_圖說.txt"]:
        op = os.path.join(CAND_DIR, old)
        if os.path.exists(op):
            os.remove(op)

    # 除外範囲（生wikitext上の開始行・文字位置・文字数）
    raw_lines = raw.split("\n")
    start_line_a = None
    start_line_b = None
    start_off_a = None
    for ln, line in enumerate(raw_lines, 1):
        if line.startswith("==《永樂大典》卷九五六一引元《河南志》"):
            start_line_a = ln
            start_off_a = len("\n".join(raw_lines[: ln - 1])) + 1
        if line.startswith("==◎古代洛陽圖十四幅的圖說=="):
            start_line_b = ln
    excluded_range = {
        "start_line_raw": start_line_a,
        "start_line_raw_second": start_line_b,
        "end_line_raw": len(raw_lines),
        "start_char_offset_raw": start_off_a,
        "raw_chars_from_start": len(raw) - start_off_a,
        "main_end_line_raw": start_line_a - 1,
        "main_raw_chars_before_excluded": start_off_a,
        "note": "「《永樂大典》卷九五六一引元《河南志》的古代洛陽圖十四幅」以降（作銘＝夏鼐『考古學報』1959年第2期の論文および圖說14篇）は、和訳対象・整形原文本文・時代別レイヤーの一次史料から除外する。参考情報として別ファイルに保存。",
    }

    def sec_meta(sec):
        paras = [b for b in sec["blocks"] if b["type"] == "paragraph"]
        subs = [b["text"] for b in sec["blocks"] if b["type"] == "heading"]
        return {
            "title": sec["title"],
            "paragraphs": len(paras),
            "subheadings": subs,
        }

    structure = {
        "source": {
            "candidate": "候補A Wikisource",
            "page_url": meta["page_url"],
            "revid": meta["revid"],
            "rev_timestamp": meta["rev_timestamp"],
            "raw_file": meta["raw_file"],
            "raw_sha256": raw_sha,
        },
        "format_rules": {
            "heading_level2": "# ",
            "heading_level3": "## ",
            "note": "〈…〉 は {{*|…}} 割り注。入れ子の割り注は 〈〈…〉〉 と二重になる。",
            "cbox": "【…】 は {{CBox|…}} 坊名枠。",
            "yl": "{{YL|…}} は表示文字のみ（括弧なし）。",
            "conversion_protection": "-{…}- は内側の文字のみ。",
            "indented_lines": "wikitext の行頭 ':'（右…の小結）は ':' を除去して段落として保持。",
            "no_character_replacement": "原文文字の置換・補訂は行わない。",
        },
        "counts": {
            "notes_markers": len(conv.notes),
            "notes_nested": sum(1 for d in conv.note_depths if d > 1),
            "cbox": len(conv.cbox),
            "yl": len(conv.yl),
        },
        "markup_anomalies": conv.anomalies,
        "sections_main": [sec_meta(s) for s in main_sections],
        "excluded_range": excluded_range,
        "excluded_reference_a": sec_meta(appendix_a),
        "excluded_reference_b": sec_meta(appendix_b),
        "outputs": {
            "main": os.path.basename(out_main),
            "excluded_reference_a": os.path.relpath(out_a, CAND_DIR).replace(os.sep, "/"),
            "excluded_reference_b": os.path.relpath(out_b, CAND_DIR).replace(os.sep, "/"),
        },
    }
    with open(os.path.join(CAND_DIR, "整形原文_構造.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(structure, f, ensure_ascii=False, indent=2)

    print("saved:", out_main, out_a, out_b)
    print("notes", len(conv.notes), "nested", sum(1 for d in conv.note_depths if d > 1), "cbox", len(conv.cbox), "yl", len(conv.yl))
    for s in sections:
        sm = sec_meta(s)
        print(" ", sm["paragraphs"], sm["title"], ("sub:" + str(len(sm["subheadings"])) if sm["subheadings"] else ""))


if __name__ == "__main__":
    main()
