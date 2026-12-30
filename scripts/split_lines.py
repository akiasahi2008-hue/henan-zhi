# -*- coding: utf-8 -*-
"""Phase 1: 整形原文（本文9部）を行分割し、行ID L0001〜 を付与する。

方針:
- 原文文字は一切変更しない。行分割のみ。
- 段落（空行区切り）を見出し行（#）と本文段落に分け、本文段落を意味単位
  （原則「。」止まり）で分割する。180字を超える単位は「，」「；」で追加分割する
  （ただし割り注 〈…〉 の内部では分割しない＝割り注は行内保持）。
- 再結合: para_no ごとに text を連接し、ブロック間を "\n\n" で結ぶと整形原文と完全一致。
- 出力: 原文/行対応表.json / 原文/行対応表.csv / 原文/河南志_行分割.txt / 原文/行分割統計.json
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAND = os.path.join(ROOT, "原文", "候補A_Wikisource")
MAIN_TXT = os.path.join(CAND, "河南志_本文_整形原文.txt")
OUT_JSON = os.path.join(ROOT, "原文", "行対応表.json")
OUT_CSV = os.path.join(ROOT, "原文", "行対応表.csv")
OUT_TXT = os.path.join(ROOT, "原文", "河南志_行分割.txt")
OUT_STATS = os.path.join(ROOT, "原文", "行分割統計.json")

MAX_UNIT = 180
TARGET_CHUNK = 150


def tokenize_notes(text: str):
    """段落を top-level の割り注 〈…〉 と通常テキストに分ける。入れ子対応。"""
    tokens = []
    buf = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "〈":
            if buf:
                tokens.append(("text", "".join(buf)))
                buf = []
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if text[j] == "〈":
                    depth += 1
                elif text[j] == "〉":
                    depth -= 1
                j += 1
            if depth != 0:
                raise ValueError("unmatched 〈 in paragraph")
            tokens.append(("note", text[i:j]))
            i = j
        else:
            buf.append(ch)
            i += 1
    if buf:
        tokens.append(("text", "".join(buf)))
    return tokens


def split_text_at_punct(s: str, puncts: str):
    """通常テキストを句読点で分割（句読点は前に残す）。"""
    out = []
    buf = []
    for ch in s:
        buf.append(ch)
        if ch in puncts:
            out.append("".join(buf))
            buf = []
    if buf:
        out.append("".join(buf))
    return out


def split_paragraph(para: str):
    """段落 -> 行テキストのリスト（原文文字は保持）。"""
    tokens = tokenize_notes(para)
    # 1) まず「。」で単位を作る。割り注は直前の単位に付く。
    units = []
    cur = []  # list of tokens

    def flush():
        nonlocal cur
        if cur:
            txt = "".join(t for _, t in cur)
            if txt:
                units.append((cur, txt))
            cur = []

    for typ, val in tokens:
        if typ == "note":
            cur.append((typ, val))
            continue
        # text: split at 。
        pieces = split_text_at_punct(val, "。")
        for k, piece in enumerate(pieces):
            cur.append(("text", piece))
            if piece.endswith("。"):
                flush()
        # 末尾が。「。」で終わらない場合はそのまま次へ
    flush()

    # 2) 長すぎる単位を「，」「；」で追加分割（割り注内は分割しない）
    lines = []
    for unit_tokens, unit_txt in units:
        if len(unit_txt) <= MAX_UNIT:
            lines.append((unit_txt, "文末「。」等の意味単位"))
            continue
        # 通常テキスト部分のみを句読点で分割し、トークン列を組み替える
        pieces = []
        for typ, val in unit_tokens:
            if typ == "note":
                pieces.append((typ, val))
            else:
                for p in split_text_at_punct(val, "，；"):
                    pieces.append((typ, p))
        # まとめ直す（TARGET_CHUNK を目安）
        chunks = []
        acc = []
        acc_len = 0
        for typ, val in pieces:
            if acc and acc_len + len(val) > TARGET_CHUNK and typ == "text":
                chunks.append("".join(t for _, t in acc))
                acc = []
                acc_len = 0
            acc.append((typ, val))
            acc_len += len(val)
        if acc:
            chunks.append("".join(t for _, t in acc))
        # ガード: 再結合が元 unit_txt と一致すること
        if "".join(chunks) != unit_txt:
            raise AssertionError("split mismatch: %r" % unit_txt[:50])
        for c in chunks:
            lines.append((c, f"長文（{len(unit_txt)}字）を句読点で追加分割"))
    return lines


def count_notes(text: str) -> int:
    # top-level・nested 両方の 〈 を数える（原文の割り注マーカー数）
    return text.count("〈")


def main():
    raw = open(MAIN_TXT, encoding="utf-8").read()
    assert raw.endswith("\n")
    blocks = raw[:-1].split("\n\n")
    rows = []
    para_no = 0
    section = ""
    section_order = 0
    line_no = 0
    for block in blocks:
        if not block:
            continue
        if block.startswith("# "):
            para_no += 1
            section_order += 1
            section = block[2:].strip()
            line_no += 1
            rows.append({
                "line_id": f"L{line_no:04d}",
                "para_no": para_no,
                "section": section,
                "section_no": section_order,
                "kind": "h2",
                "scope": "translate",
                "text": block,
                "has_note": False,
                "note_markers": 0,
                "split_basis": "部見出し（# 部名）",
            })
            continue
        para_no += 1
        lines = split_paragraph(block)
        for k, (txt, basis) in enumerate(lines, 1):
            line_no += 1
            rows.append({
                "line_id": f"L{line_no:04d}",
                "para_no": para_no,
                "section": section,
                "section_no": section_order,
                "kind": "prose",
                "scope": "translate",
                "text": txt,
                "has_note": "〈" in txt,
                "note_markers": count_notes(txt),
                "line_in_para": k,
                "lines_in_para": len(lines),
                "split_basis": basis,
            })

    # 再結合検証
    rebuilt_blocks = []
    cur_para = None
    cur_text = []
    for r in rows:
        if r["para_no"] != cur_para:
            if cur_para is not None:
                rebuilt_blocks.append("".join(cur_text))
            cur_para = r["para_no"]
            cur_text = []
        cur_text.append(r["text"])
    if cur_para is not None:
        rebuilt_blocks.append("".join(cur_text))
    rebuilt = "\n\n".join(rebuilt_blocks) + "\n"
    rejoin_ok = rebuilt == raw
    if not rejoin_ok:
        # 差分位置
        for i, (a, b) in enumerate(zip(rebuilt, raw)):
            if a != b:
                raise SystemExit(f"rejoin mismatch at {i}: {rebuilt[i:i+40]!r} != {raw[i:i+40]!r}")
        raise SystemExit(f"rejoin mismatch lengths {len(rebuilt)} != {len(raw)}")

    # 統計
    sec_stats = []
    order = []
    for r in rows:
        if r["section"] not in order:
            order.append(r["section"])
    for sec in order:
        srows = [r for r in rows if r["section"] == sec]
        prose = [r for r in srows if r["kind"] == "prose"]
        sec_stats.append({
            "section": sec,
            "first_line_id": srows[0]["line_id"],
            "last_line_id": srows[-1]["line_id"],
            "total_lines": len(srows),
            "translate_lines": len(srows),
            "prose_lines": len(prose),
            "paragraphs": len(set(r["para_no"] for r in prose)),
            "chars_incl_headings": sum(len(r["text"]) for r in srows),
            "chars_prose": sum(len(r["text"]) for r in prose),
            "lines_with_note": sum(1 for r in prose if r["has_note"]),
            "note_markers": sum(r["note_markers"] for r in prose),
            "long_split_lines": sum(1 for r in prose if "追加分割" in r["split_basis"]),
        })
    stats = {
        "total_lines": len(rows),
        "kinds": {"h2": sum(1 for r in rows if r["kind"] == "h2"), "prose": sum(1 for r in rows if r["kind"] == "prose")},
        "scopes": {"translate": len(rows), "exclude": 0},
        "paragraphs": len(set(r["para_no"] for r in rows)),
        "rejoin_verified": rejoin_ok,
        "rejoin_chars_without_newlines": len(rebuilt.replace("\n", "")),
        "original_chars_without_newlines": len(raw.replace("\n", "")),
        "max_line_chars": max(len(r["text"]) for r in rows),
        "avg_line_chars": round(sum(len(r["text"]) for r in rows) / len(rows), 1),
        "policy": {
            "split_unit": "原則「。」止まりの意味単位。180字超は「，」「；」で追加分割（割り注内部は分割しない）。",
            "notes": "割り注 〈…〉 は行内保持（行内の存在数を note_markers に記録、入れ子含む）。",
            "rejoin": "para_no ごとに text を連接し、ブロック間を改行2つで連結すると整形原文と一致。",
            "heading": "部見出し行は text に '# 部名' を保持したまま1行とする。",
        },
        "per_section": sec_stats,
    }
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"stats": stats, "rows": rows}, f, ensure_ascii=False, indent=2)
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["line_id", "para_no", "section", "kind", "scope", "text", "has_note", "note_markers", "split_basis"])
        for r in rows:
            w.writerow([r["line_id"], r["para_no"], r["section"], r["kind"], r["scope"], r["text"], r["has_note"], r["note_markers"], r["split_basis"]])
    with open(OUT_TXT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(r["text"] for r in rows) + "\n")
    with open(OUT_STATS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print("total lines", stats["total_lines"], "kinds", stats["kinds"], "paragraphs", stats["paragraphs"])
    print("rejoin", rejoin_ok, "chars", stats["rejoin_chars_without_newlines"])
    for s in sec_stats:
        print(f"  {s['section']}: {s['first_line_id']}–{s['last_line_id']} lines={s['total_lines']} prose={s['prose_lines']} paras={s['paragraphs']} withNote={s['lines_with_note']} notes={s['note_markers']} longSplit={s['long_split_lines']}")


if __name__ == "__main__":
    main()
