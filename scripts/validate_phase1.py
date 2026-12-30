# -*- coding: utf-8 -*-
"""河南志 Phase 1 検証スクリプト。全チェック合格で exit 0（ERROR 0）。"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

checks = []
errors = []


def check(name, cond, detail=""):
    checks.append({"name": name, "ok": bool(cond), "detail": str(detail)[:200]})
    if not cond:
        errors.append(f"{name}: {detail}")


def main():
    # 必須ファイル
    required = [
        "原文/候補A_Wikisource/河南志_本文_整形原文.txt", "原文/行対応表.json", "原文/行対応表.csv", "原文/河南志_行分割.txt", "原文/行分割統計.json",
        "原文/校注.json",
        "和訳/河南志_和訳.json", "和訳/河南志_和訳.txt", "和訳/河南志_和訳.md", "和訳/訳文統計.json",
        "解説/抽出_全体.json", "解説/GIS対応表_唐レイヤー.json", "解説/GIS対応表_北魏レイヤー.json",
        "PHASE1_REPORT.md",
    ]
    for i in range(1, 10):
        required.append(f"和訳/訳文/{i:02d}_" + ["京城門坊街隅古跡", "周城古跡", "後漢城闕古跡", "魏城闕古跡", "晉城闕古跡", "後魏城闕古跡", "隋城闕古跡", "唐城闕古跡", "宋城闕古跡"][i - 1] + ".json")
        required.append(f"解説/抽出_{i:02d}_" + ["京城門坊街隅古跡", "周城古跡", "後漢城闕古跡", "魏城闕古跡", "晉城闕古跡", "後魏城闕古跡", "隋城闕古跡", "唐城闕古跡", "宋城闕古跡"][i - 1] + ".json")
    for rel in required:
        check("file_exists:" + rel, os.path.exists(os.path.join(ROOT, rel)), rel)

    # 1. 行分割
    main_txt = open(os.path.join(ROOT, "原文", "候補A_Wikisource", "河南志_本文_整形原文.txt"), encoding="utf-8").read()
    lt = json.load(open(os.path.join(ROOT, "原文", "行対応表.json"), encoding="utf-8"))
    rows = lt["rows"]
    check("lines_total_2003", len(rows) == 2003, len(rows))
    check("lines_kinds", lt["stats"]["kinds"] == {"h2": 9, "prose": 1994}, lt["stats"]["kinds"])
    check("lines_ids_contiguous", [r["line_id"] for r in rows] == [f"L{i:04d}" for i in range(1, 2004)], "line ids")
    # 再結合一致
    blocks, cur, cur_text = [], None, []
    for r in rows:
        if r["para_no"] != cur:
            if cur is not None:
                blocks.append("".join(cur_text))
            cur, cur_text = r["para_no"], []
        cur_text.append(r["text"])
    blocks.append("".join(cur_text))
    rebuilt = "\n\n".join(blocks) + "\n"
    check("rejoin_exact_main", rebuilt == main_txt, "rejoin mismatch")
    # 行分割.txt の行数一致
    split_txt_lines = [x for x in open(os.path.join(ROOT, "原文", "河南志_行分割.txt"), encoding="utf-8").read().split("\n") if x != ""]
    check("split_txt_lines", len(split_txt_lines) == len(rows) and split_txt_lines == [r["text"] for r in rows], len(split_txt_lines))

    # 2. 和訳
    trdoc = json.load(open(os.path.join(ROOT, "和訳", "河南志_和訳.json"), encoding="utf-8"))
    trows = trdoc["rows"]
    check("translation_rows_2003", len(trows) == 2003, len(trows))
    check("translation_all_nonempty", all(r["translation"].strip() for r in trows), "empty translation")
    check("translation_line_ids_match", [r["line_id"] for r in trows] == [r["line_id"] for r in rows], "id mismatch")
    bad_lac, bad_note, bad_cbox = [], [], []
    for r in trows:
        s, t = r["text"], r["translation"]
        if s.count("□") != t.count("□") or s.count("口") != t.count("口"):
            bad_lac.append(r["line_id"])
        if s.count("〈") != t.count("〈") or s.count("〉") != t.count("〉"):
            bad_note.append(r["line_id"])
        if s.count("【") != t.count("【") or s.count("】") != t.count("】"):
            bad_cbox.append(r["line_id"])
    check("translation_lacuna_preserved", not bad_lac, bad_lac[:20])
    check("translation_note_markers_preserved", not bad_note, bad_note[:20])
    check("translation_cbox_preserved", not bad_cbox, bad_cbox[:20])
    st = json.load(open(os.path.join(ROOT, "和訳", "訳文統計.json"), encoding="utf-8"))
    check("translation_stats_2003", st["translated_lines"] == 2003 and st["missing_lines"] == 0, st.get("missing_lines"))
    check("translation_chars", st["translation_chars"] == sum(len(r["translation"]) for r in trows) and st["translation_chars"] > st["original_chars"], st["translation_chars"])
    check("lacuna_totals", st["lacuna_check"]["box_chars_source"] == 24 and st["lacuna_check"]["kou_chars_source"] == 186 and st["lacuna_check"]["note_markers_source"] == 867, st["lacuna_check"])
    # 個別JSONと統合一致
    for i, sec in enumerate(["京城門坊街隅古跡", "周城古跡", "後漢城闕古跡", "魏城闕古跡", "晉城闕古跡", "後魏城闕古跡", "隋城闕古跡", "唐城闕古跡", "宋城闕古跡"], 1):
        p = os.path.join(ROOT, "和訳", "訳文", f"{i:02d}_{sec}.json")
        d = json.load(open(p, encoding="utf-8"))
        exp = {r["line_id"]: r["translation"] for r in trows if r["section"] == sec}
        check(f"translation_section_json_{i}", d == exp, f"{len(d)} vs {len(exp)}")
    # 割り注・訳者補足の区別: 訳文に訳補以外の注記がないことは強制しないが、〈〉カウントは上で検証済み

    # 3. 抽出
    whole = json.load(open(os.path.join(ROOT, "解説", "抽出_全体.json"), encoding="utf-8"))
    valid_cats = {"坊", "寺観", "邸宅官署", "宮殿", "門", "池園", "橋渠", "人物", "用語"}
    valid_eras = ["周", "漢", "魏", "晉", "北魏", "隋", "唐", "五代", "宋", "金", "元"]
    ids = {r["line_id"] for r in rows}
    all_items = []
    for s in whole["sections"]:
        d = json.load(open(os.path.join(ROOT, "解説", s["file"]), encoding="utf-8"))
        check(f"extract_file_count_{s['file']}", len(d["items"]) == s["count"] == d["count"], len(d["items"]))
        all_items.extend(d["items"])
    check("extract_total_matches", len(all_items) == whole["count"], whole["count"])
    check("extract_id_unique", len({x["id"] for x in all_items}) == len(all_items), "duplicate ids")
    bad = []
    for x in all_items:
        if x["category"] not in valid_cats:
            bad.append((x["id"], "cat"))
        if x["era"] not in valid_eras:
            bad.append((x["id"], "era"))
        if x["confidence"] not in ("高", "中", "低"):
            bad.append((x["id"], "conf"))
        if not x["line_ids"] or any(l not in ids for l in x["line_ids"]):
            bad.append((x["id"], "line"))
        if not x["era_basis"] or not x["section"]:
            bad.append((x["id"], "basis"))
    check("extract_items_valid", not bad, bad[:20])
    cats = collections.Counter(x["category"] for x in all_items)
    eras = collections.Counter(x["era"] for x in all_items)
    check("extract_categories", dict(cats) == whole["by_category"], dict(cats))
    check("extract_eras", dict(eras) == whole["by_era"], dict(eras))
    check("extract_all_eras_present", all(e in eras for e in valid_eras), dict(eras))
    check("extract_has_jin_yuan", eras["金"] >= 1 and eras["元"] >= 1, (eras["金"], eras["元"]))
    # 坊120が抽出に含まれること
    jing = json.load(open(os.path.join(ROOT, "解説", "抽出_01_京城門坊街隅古跡.json"), encoding="utf-8"))
    cw = json.load(open(os.path.join(ROOT, "原文", "phase0_fang_crosswalk.json"), encoding="utf-8"))
    jing_fang_names = {x["name"] for x in jing["items"] if x["category"] == "坊"}
    missing_fangs = [r["heading_name"] for r in cw["rows"] if r["heading_name"] not in jing_fang_names]
    check("extract_fangs_120_present", not missing_fangs, missing_fangs[:10])
    # 要確認注記の存在（明記なき時代推定）
    unconfirmed = [x for x in all_items if "要確認" in x.get("note", "") or x["confidence"] == "低"]
    check("extract_unconfirmed_marked", len(unconfirmed) > 0, len(unconfirmed))

    # 4. GIS
    tg = json.load(open(os.path.join(ROOT, "解説", "GIS対応表_唐レイヤー.json"), encoding="utf-8"))
    check("tang_fang_summary", tg["fang_summary"]["total"] == 120 and tg["fang_summary"]["対応"] == 99 and tg["fang_summary"]["推定同定（要確認）"] == 5 and tg["fang_summary"]["未収録"] == 16, tg["fang_summary"])
    check("tang_facility_summary", tg["facility_summary"] == {"total": 226, "未収録": 106, "対応": 110, "推定同定（要確認）": 10}, tg["facility_summary"])
    check("tang_existing_counts", tg["existing_support"]["total"] == 541 and tg["existing_support"]["placed"] == 416 and tg["existing_support"]["unplaced"] == 125, tg["existing_support"])
    # GIS ID 実在確認（読み取り）
    mapdir = os.path.join(os.path.dirname(ROOT), "洛陽伽藍記", "map", "data")
    tang = json.load(open(os.path.join(mapdir, "tang.json"), encoding="utf-8"))
    tf = json.load(open(os.path.join(mapdir, "tang_facilities.json"), encoding="utf-8"))
    tang_fang_ids = {f["id"] for f in tang["fangs"]}
    tang_fac_ids = {f["id"] for f in tf["facilities"]}
    bad_gis = [x["henanzhi_name"] for x in tg["fang_matches"] if x["gis_id"] and x["gis_id"] not in tang_fang_ids]
    bad_gis += [x["henanzhi_name"] for x in tg["facility_matches"] if x["gis_id"] and x["gis_id"] not in tang_fac_ids]
    check("tang_gis_ids_exist", not bad_gis, bad_gis[:10])
    bg = json.load(open(os.path.join(ROOT, "解説", "GIS対応表_北魏レイヤー.json"), encoding="utf-8"))
    check("bei_fang_summary", bg["fang_summary"] == {"total": 32, "対応": 21, "未収録": 9, "推定同定（要確認）": 2}, bg["fang_summary"])
    check("bei_place_summary", bg["place_summary"] == {"total": 98, "対応": 34, "未収録": 61, "推定同定（要確認）": 3}, bg["place_summary"])
    bf = json.load(open(os.path.join(mapdir, "fang.json"), encoding="utf-8"))
    bp = json.load(open(os.path.join(mapdir, "places.json"), encoding="utf-8"))
    bei_fang_ids = {f["id"] for f in bf["fang"]}
    bei_place_ids = {p["id"] for p in bp["places"]}
    bad_b = [x["henanzhi_name"] for x in bg["fang_matches"] if x["gis_id"] and x["gis_id"] not in bei_fang_ids]
    bad_b += [x["henanzhi_name"] for x in bg["place_matches"] if x["gis_id"] and x["gis_id"] not in bei_place_ids]
    check("bei_gis_ids_exist", not bad_b, bad_b[:10])

    # 5. 校注
    notes = json.load(open(os.path.join(ROOT, "原文", "校注.json"), encoding="utf-8"))
    check("notes_count_20", notes["count"] == len(notes["notes"]) == 20, notes["count"])
    bad_n = [n["id"] for n in notes["notes"] if n["line_id"] not in ids or not all(k in n for k in ("original", "reading", "type", "basis", "confidence", "translation_note"))]
    check("notes_valid", not bad_n, bad_n)

    # 6. git: Phase 0 commit まで・Phase 1 未commit
    def git(*args):
        r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    rc, log, _ = git("log", "--reverse", "--format=%H")
    commits = [x for x in log.split("\n") if x]
    check("git_phase0_phase1_history", len(commits) >= 3, commits)
    check("git_phase0_hash", len(commits) >= 2 and commits[1] == "cfc35df48aecf666e1042230b4c90a66f9502eb8", commits[1] if len(commits) > 1 else "")
    check("git_phase1_hash", len(commits) >= 3 and commits[2] == "b1020d19963e2012384a876d8e01a96cae48ceb4", commits[2] if len(commits) > 2 else "")
    rc, status, _ = git("status", "--porcelain")
    tracked_changed = [l for l in status.split("\n") if l and not l.startswith("??")]
    check("git_tracked_clean", not tracked_changed, tracked_changed[:10])

    # 7. 認証情報ファイルなし
    susp = []
    for dp, ds, fs in os.walk(ROOT):
        if ".git" in dp:
            continue
        for fn in fs:
            if fn in ("_ftpinfo.py", ".env") or fn.startswith(".env."):
                susp.append(os.path.join(dp, fn))
    check("no_credentials_files", not susp, susp)

    ok = sum(1 for c in checks if c["ok"])
    print(f"checks: {ok}/{len(checks)} passed")
    if errors:
        for e in errors:
            print("ERROR:", e)
        print(f"ERROR {len(errors)}")
        sys.exit(1)
    print("ERROR 0")


if __name__ == "__main__":
    main()
