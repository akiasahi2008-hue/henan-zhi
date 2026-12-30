# -*- coding: utf-8 -*-
"""Phase 1: 訳文TSV（和訳/訳文/*.txt、形式 L####|||訳文）を統合し、JSON・TXT・MD・統計を生成。

- 独自翻訳。既訳・他プロジェクトの訳文は参照・転載していない。
- 割り注は訳文でも 〈…〉 で保持（原文割り注）。訳者補足は （訳補：…）、校注は 原文/校注.json に分離。
- 検証: 全行1対1、欠字 □/口 の数一致、割り注 〈 の数一致、坊名枠 【 の数一致。
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TR_DIR = os.path.join(ROOT, "和訳", "訳文")
LINE_TABLE = os.path.join(ROOT, "原文", "行対応表.json")
OUT_JSON = os.path.join(ROOT, "和訳", "河南志_和訳.json")
OUT_TXT = os.path.join(ROOT, "和訳", "河南志_和訳.txt")
OUT_MD = os.path.join(ROOT, "和訳", "河南志_和訳.md")
OUT_STATS = os.path.join(ROOT, "和訳", "訳文統計.json")


def parse_tsv():
    tr = {}
    errors = []
    files = sorted(glob.glob(os.path.join(TR_DIR, "*.txt")))
    for path in files:
        base = os.path.splitext(os.path.basename(path))[0]
        for ln, line in enumerate(open(path, encoding="utf-8").read().split("\n"), 1):
            if not line.strip():
                continue
            parts = line.split("|||")
            if len(parts) != 2:
                errors.append(f"{base}:{ln}: delimiter error")
                continue
            lid, txt = parts[0].strip(), parts[1]
            if lid in tr:
                errors.append(f"duplicate line_id {lid}")
                continue
            tr[lid] = txt
    return tr, errors


def main():
    data = json.load(open(LINE_TABLE, encoding="utf-8"))
    rows = data["rows"]
    tr, errors = parse_tsv()
    expected = [r["line_id"] for r in rows]
    missing = [lid for lid in expected if lid not in tr]
    extra = [lid for lid in tr if lid not in set(expected)]
    if missing:
        errors.append(f"missing translations: {missing[:20]} ({len(missing)})")
    if extra:
        errors.append(f"extra translations: {extra[:20]}")

    merged_rows = []
    for r in rows:
        lid = r["line_id"]
        t = tr.get(lid, "")
        s = r["text"]
        # 保持チェック
        if s.count("□") != t.count("□"):
            errors.append(f"{lid}: □ count mismatch")
        if s.count("口") != t.count("口"):
            errors.append(f"{lid}: 口 count mismatch")
        if s.count("〈") != t.count("〈") or s.count("〉") != t.count("〉"):
            errors.append(f"{lid}: note marker 〈〉 mismatch ({s.count('〈')}/{t.count('〈')})")
        if s.count("【") != t.count("【") or s.count("】") != t.count("】"):
            errors.append(f"{lid}: CBox 【】 mismatch")
        merged_rows.append({
            "line_id": lid,
            "para_no": r["para_no"],
            "section": r["section"],
            "section_no": r["section_no"],
            "kind": r["kind"],
            "text": s,
            "translation": t,
            "has_note": r["has_note"],
            "note_markers": r["note_markers"],
        })

    if errors:
        for e in errors[:50]:
            print("ERROR:", e)
        print(f"ERROR {len(errors)}")
        sys.exit(1)

    # 統計
    sections = []
    for sec in [s["section"] for s in data["stats"]["per_section"]]:
        srows = [r for r in merged_rows if r["section"] == sec]
        sections.append({
            "section": sec,
            "first_line_id": srows[0]["line_id"],
            "last_line_id": srows[-1]["line_id"],
            "lines": len(srows),
            "translated_lines": sum(1 for r in srows if r["translation"]),
            "missing_lines": sum(1 for r in srows if not r["translation"]),
            "original_chars": sum(len(r["text"]) for r in srows),
            "translation_chars": sum(len(r["translation"]) for r in srows),
            "lines_with_note": sum(1 for r in srows if r["has_note"]),
            "note_markers": sum(r["note_markers"] for r in srows),
            "complete": all(r["translation"] for r in srows),
        })
    stats = {
        "total_lines": len(merged_rows),
        "translated_lines": sum(1 for r in merged_rows if r["translation"]),
        "missing_lines": sum(1 for r in merged_rows if not r["translation"]),
        "original_chars": sum(len(r["text"]) for r in merged_rows),
        "translation_chars": sum(len(r["translation"]) for r in merged_rows),
        "sections": sections,
        "lacuna_check": {
            "box_chars_source": sum(r["text"].count("□") for r in merged_rows),
            "box_chars_translation": sum(r["translation"].count("□") for r in merged_rows),
            "kou_chars_source": sum(r["text"].count("口") for r in merged_rows),
            "kou_chars_translation": sum(r["translation"].count("口") for r in merged_rows),
            "note_markers_source": sum(r["text"].count("〈") for r in merged_rows),
            "note_markers_translation": sum(r["translation"].count("〈") for r in merged_rows),
        },
        "policy": {
            "translation": "独自翻訳（現代日本語）。既訳は参照・転載していない。",
            "notes": "原文の割り注 〈…〉 は訳文でも 〈…〉 で保持。訳者補足は （訳補：…）、校注は 原文/校注.json に分離。",
            "lacuna": "欠字 □・口 は訳文でもそのまま保持し、補読しない。",
            "basis": "暫定底本: Wikisource 河南志 revid 2631972（底本未確定）。標準校訂本: 高敏点校『河南志』中華書局1994。",
        },
    }

    # 個別JSON（セクションごと）
    sec_names = {s["section"]: f"{i+1:02d}_{s['section']}.json" for i, s in enumerate(stats["sections"])}
    for sec, fname in sec_names.items():
        d = {r["line_id"]: r["translation"] for r in merged_rows if r["section"] == sec}
        with open(os.path.join(TR_DIR, fname), "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)

    out = {
        "title": "河南志 和訳（Phase 1・本文9部）",
        "source": "暫定底本: Wikisource「河南志」revid 2631972（底本未確定）。標準校訂本: 高敏点校『河南志』中華書局1994。識典古籍・ctextは対校参照のみ。",
        "note": "独自翻訳。割り注は 〈…〉 で保持し、訳者補足・校注と区別する。欠字 □・口 は保持し補読しない。",
        "stats": stats,
        "rows": merged_rows,
    }
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    with open(OUT_STATS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    with open(OUT_TXT, "w", encoding="utf-8", newline="\n") as f:
        for r in merged_rows:
            f.write(f"[{r['line_id']}] ({r['section']}) {r['translation']}\n")

    with open(OUT_MD, "w", encoding="utf-8", newline="\n") as f:
        f.write("# 河南志 和訳（Phase 1・本文9部）\n\n")
        f.write("暫定底本: Wikisource「河南志」revid 2631972（底本未確定）。独自翻訳。割り注は 〈…〉 で保持。欠字は保持。\n\n")
        cur = None
        for r in merged_rows:
            if r["section"] != cur:
                cur = r["section"]
                f.write(f"\n## {cur}\n\n")
            if r["kind"] == "h2":
                continue
            f.write(f"**{r['line_id']}** {r['translation']}  \n")
            f.write(f"<sub>原文: {r['text']}</sub>\n\n")

    print("translated", stats["translated_lines"], "/", stats["total_lines"], "translation chars", stats["translation_chars"], "original chars", stats["original_chars"])
    print("lacuna", stats["lacuna_check"])
    for s in stats["sections"]:
        print(f"  {s['section']}: {s['translated_lines']}/{s['lines']} orig={s['original_chars']} tr={s['translation_chars']} notes={s['note_markers']}")


if __name__ == "__main__":
    main()
