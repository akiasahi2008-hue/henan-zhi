# -*- coding: utf-8 -*-
"""河南志 Phase 0 検証スクリプト。エラー0で exit 0。"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import phase0_build_source as p  # noqa: E402
import phase0_stats as st  # noqa: E402

CAND = os.path.join(ROOT, "原文", "候補A_Wikisource")
errors = []
checks = []


def check(name, cond, detail=""):
    checks.append({"name": name, "ok": bool(cond), "detail": detail})
    if not cond:
        errors.append(f"{name}: {detail}")


def main():
    # 1. 必須ファイル
    required = [
        "AGENTS.md", "DESIGN.md", "TASKS.md", "README.md", ".gitignore", "PHASE0_REPORT.md",
        "原文/README.md", "原文/利用条件記録.md", "原文/校注_要確認.md",
        "原文/phase0_metrics.json", "原文/phase0_overlap.json", "原文/phase0_lacuna_audit.json",
        "原文/phase0_fang_crosswalk.json", "原文/phase0_fang_crosswalk.csv",
        "原文/候補A_Wikisource/raw/source_meta.json",
        "原文/候補A_Wikisource/河南志_本文_整形原文.txt",
        "原文/候補A_Wikisource/整形原文_構造.json",
        "原文/候補A_Wikisource/除外_参考_考古學報1959/除外_考古學報1959_圖十四幅記事.txt",
        "原文/候補A_Wikisource/除外_参考_考古學報1959/除外_考古學報1959_圖說14幅.txt",
        "原文/候補B_識典古籍_CADAL01024749/source_meta.json",
        "原文/候補C_ctext_310117/source_meta.json",
        "原文/候補D_高敏点校_中華書局1994/source_meta.json",
        "原文/候補E_その他/source_meta.json",
        "和訳/.gitkeep", "解説/.gitkeep", "assets/.gitkeep",
    ]
    for rel in required:
        check("file_exists:" + rel, os.path.exists(os.path.join(ROOT, rel)), rel)

    # 2. raw wikitext のsha256
    meta = json.load(open(os.path.join(CAND, "raw", "source_meta.json"), encoding="utf-8"))
    raw = open(os.path.join(CAND, "raw", meta["raw_file"]), encoding="utf-8").read()
    sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    check("raw_sha256", sha == meta["wikitext_sha256"], sha)

    # 3. 構造
    structure = json.load(open(os.path.join(CAND, "整形原文_構造.json"), encoding="utf-8"))
    check("structure_main_sections_9", len(structure["sections_main"]) == 9, str(len(structure["sections_main"])))
    expected_titles = ["京城門坊街隅古跡", "周城古跡", "後漢城闕古跡", "魏城闕古跡", "晉城闕古跡", "後魏城闕古跡", "隋城闕古跡", "唐城闕古跡", "宋城闕古跡"]
    check("structure_titles", [s["title"] for s in structure["sections_main"]] == expected_titles, str([s["title"] for s in structure["sections_main"]]))

    # 4. 整形原文の再現一致・文字保存
    blocks, conv = p.parse_blocks(raw, keep_markers=True)
    blocks_plain, _ = p.parse_blocks(raw, keep_markers=False)
    secs = p.split_sections(blocks)
    main_expected = p.join_blocks([b for sec in secs[:9] for b in ([{"type": "heading", "level": 2, "text": sec["title"]}] + sec["blocks"])])
    main_actual = open(os.path.join(CAND, "河南志_本文_整形原文.txt"), encoding="utf-8").read()
    check("main_reproducible", main_expected == main_actual, "main text differs from rebuild")
    a = "\n".join(p.strip_markers(p.join_blocks(blocks)).split())
    b = "\n".join(p.join_blocks(blocks_plain).split())
    check("character_preservation", a == b, "marker-stripped != plain conversion")

    # 5. マークアップ残存なし
    bad = []
    for pat in ["{{", "}}", "[[", "]]", "'''", "-{", "}-", "<small>", "</small>", "=="]:
        if pat in main_actual:
            bad.append((pat, main_actual.count(pat)))
    check("no_markup_leftovers", not bad, str(bad))

    # 6. 除外範囲
    excl = structure["excluded_range"]
    check("excluded_start_line", excl["start_line_raw"] == 2513, str(excl["start_line_raw"]))
    check("excluded_start_offset", excl["start_char_offset_raw"] == 55981, str(excl["start_char_offset_raw"]))
    check("excluded_raw_chars", excl["raw_chars_from_start"] == 8863, str(excl["raw_chars_from_start"]))
    check("main_excludes_1959_article", ("考古學報" not in main_actual) and ("圖十四幅" not in main_actual) and ("編者按" not in main_actual), "excluded text found in main")
    excl_a = open(os.path.join(CAND, "除外_参考_考古學報1959", "除外_考古學報1959_圖十四幅記事.txt"), encoding="utf-8").read()
    excl_b = open(os.path.join(CAND, "除外_参考_考古學報1959", "除外_考古學報1959_圖說14幅.txt"), encoding="utf-8").read()
    check("excluded_reference_a_not_main", "《永樂大典》卷九五六一引元《河南志》" in excl_a, "excluded a missing")
    check("excluded_reference_b_14_maps", len(re.findall(r"(?m)^## 圖", excl_b)) == 14, "map subheads")

    # 7. 統計値
    metrics = json.load(open(os.path.join(ROOT, "原文", "phase0_metrics.json"), encoding="utf-8"))
    mt = metrics["main"]["totals"]
    stats_calc = [st.section_stats(s) for s in secs[:9]]
    calc_tot = {
        "paragraphs": sum(x["paragraphs"] for x in stats_calc),
        "chars_excl_ws_excl_markers": sum(x["chars_excl_ws_excl_markers"] for x in stats_calc),
        "notes_markers": sum(x["notes_markers"] for x in stats_calc),
        "cbox_markers": sum(x["cbox_markers"] for x in stats_calc),
    }
    for k, v in calc_tot.items():
        check("metrics_" + k, mt[k] == v, f"{mt[k]} != {v}")
    check("metrics_notes_total_899", mt["notes_markers"] + metrics["excluded_reference_a"]["stats"]["notes_markers"] + metrics["excluded_reference_b"]["stats"]["notes_markers"] == 899, "notes sum")
    check("metrics_notes_main_867", mt["notes_markers"] == 867, str(mt["notes_markers"]))
    check("metrics_cbox_121", mt["cbox_markers"] == 121, str(mt["cbox_markers"]))
    check("metrics_main_paras_1232", mt["paragraphs"] == 1232, str(mt["paragraphs"]))
    check("metrics_main_chars_44638", mt["chars_excl_ws_excl_markers"] == 44638, str(mt["chars_excl_ws_excl_markers"]))
    lac = mt["lacuna"]
    check("lacuna_box_24", lac["box_marker_count"] == 24 and lac["deficit_box"] == 24, str(lac))
    check("lacuna_kou_total_186", lac["kou_char_count"] == 186, str(lac["kou_char_count"]))
    check("lacuna_kou_178", lac["deficit_kou"] == 178, str(lac["deficit_kou"]))
    check("lacuna_confirmed_202", lac["deficit_total_confirmed"] == 202, str(lac["deficit_total_confirmed"]))
    check("lacuna_ordinary_5_uncertain_3", lac["ordinary_kou"] == 5 and lac["uncertain_kou"] == 3, str(lac))
    check("lacuna_spans_71", lac["spans_total"] == 71, str(lac["spans_total"]))
    audit = json.load(open(os.path.join(ROOT, "原文", "phase0_lacuna_audit.json"), encoding="utf-8"))
    check("lacuna_audit_spans", len(audit["spans"]) == 71, str(len(audit["spans"])))
    check("markup_anomalies_5", len(metrics["markup_anomalies"]) == 5, str(len(metrics["markup_anomalies"])))

    # 8. 坊三者突合
    cw = json.load(open(os.path.join(ROOT, "原文", "phase0_fang_crosswalk.json"), encoding="utf-8"))
    cs = cw["summary"]
    check("fang_rows_120", len(cw["rows"]) == 120, str(len(cw["rows"])))
    check("fang_subtotal_ok", cs["subtotal_ok"] and cs["subtotal_declared"] == [27, 44, 17, 32] and cs["subtotal_actual"] == [27, 44, 17, 32], str(cs))
    check("fang_prose_counts", cs["prose_names_after_split"] == 115 and cs["prose_exact"] == 110 and cs["prose_variant"] == 5 and cs["prose_missing"] == 5, str(cs))
    check("fang_tang_counts", cs["tang_exact_normalized"] == 99 and cs["tang_variant"] == 5 and cs["tang_not_in_tang"] == 16 and len(cs["tang_only"]) == 4, str(cs))
    check("fang_cbox_counts", cs["cbox_markers"] == 121 and cs["cbox_heading_markers"] == 119 and cs["cbox_in_notes"] == 2, str(cs))
    with open(os.path.join(ROOT, "原文", "phase0_fang_crosswalk.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    check("fang_csv_rows", len(rows) == 121 and len(rows[0]) >= 9, str(len(rows)))
    # 代表的な異同が校注候補に入っていること
    notes_blob = json.dumps(cw["notes_for_collation"], ensure_ascii=False)
    for kw in ["正乎", "惠調", "延福", "臨闐", "道政", "道術", "元吉坊", "遊藝坊", "永通利仁", "北市"]:
        check("crosswalk_note_has:" + kw, kw in notes_blob, kw)

    # 9. 重複率・GIS
    ov = json.load(open(os.path.join(ROOT, "原文", "phase0_overlap.json"), encoding="utf-8"))
    check("era_tags_include_jin_yuan", ("金" in ov["era_tags"] and "元" in ov["era_tags"]), str(ov["era_tags"]))
    ng = ov["tang_liangjing_overlap"]["character_ngram"]["B1_ctext273359_巻五全文"]["n8"]
    check("ngram_b1_n8", ng["henanzhi_to_tang_pct"] == 11.3 and ng["tang_to_henanzhi_pct"] == 17.8, str(ng))
    no = ov["tang_liangjing_overlap"]["item_name_overlap"]
    check("name_overlap_temples", no["寺観"]["hit"] == 45 and no["寺観"]["total"] == 50, str(no["寺観"]))
    check("name_overlap_residences", no["邸宅官署"]["hit"] == 261 and no["邸宅官署"]["total"] == 491, str(no["邸宅官署"]))
    check("name_overlap_fang", no["坊"]["hit"] == 105 and no["坊"]["total"] == 108, str(no["坊"]))
    gis = ov["gis_materials"]
    check("gis_existing_counts", gis["existing_total"] == 541 and gis["existing_placed"] == 416 and gis["existing_unplaced"] == 125, str({k: gis.get(k) for k in ("existing_total", "existing_placed", "existing_unplaced")}))
    check("gis_unplaced_hit", gis["existing_unplaced_name_in_henanzhi"]["hit"] == 102 and gis["existing_unplaced_name_in_henanzhi"]["total"] == 125, str(gis["existing_unplaced_name_in_henanzhi"]))
    check("gis_subsections_counts", ov["tang_subsections_candidates_approx"]["上陽宮"]["candidate_unique_count"] == 36 and ov["tang_subsections_candidates_approx"]["東都苑"]["candidate_unique_count"] == 39, str({k: v["candidate_unique_count"] for k, v in ov["tang_subsections_candidates_approx"].items()}))

    # 10. git 初回コミットが指示書3ファイルのみ・以降のコミットなし
    def git(*args):
        r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    rc, log, _ = git("log", "--reverse", "--format=%H")
    commits = [x for x in log.split("\n") if x]
    check("git_has_commit", len(commits) >= 1, str(commits))
    check("git_has_phase0_history", len(commits) >= 2, f"commits={len(commits)}")
    if commits:
        rc, files, _ = git("show", "--pretty=", "--name-only", commits[0])
        fset = sorted(x for x in files.split("\n") if x)
        check("git_initial_files_3", fset == ["AGENTS.md", "DESIGN.md", "TASKS.md"], str(fset))
        check("git_phase0_commit", len(commits) >= 2 and commits[1] == "cfc35df48aecf666e1042230b4c90a66f9502eb8", commits[1] if len(commits) > 1 else "")
    rc, status, _ = git("status", "--porcelain")
    tracked_changed = [l for l in status.split("\n") if l and not l.startswith("??")]
    check("git_tracked_clean_after_initial_commit", not tracked_changed, str(tracked_changed))
    rc, remote, _ = git("remote", "get-url", "origin")
    check("git_remote", remote == "https://github.com/akiasahi2008-hue/henan-zhi.git", remote)

    # 11. 認証情報の混入なし（簡易）
    suspicious = []
    for dirpath, _dirs, files in os.walk(ROOT):
        if ".git" in dirpath:
            continue
        for fn in files:
            if fn in ("_ftpinfo.py", ".env") or fn.startswith(".env."):
                suspicious.append(os.path.join(dirpath, fn))
    check("no_credentials_files", not suspicious, str(suspicious))

    # 結果表示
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
