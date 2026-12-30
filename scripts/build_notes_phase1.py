# -*- coding: utf-8 -*-
"""Phase 1: 校注候補 JSON を生成（原文/校注.json）。原文は書き換えない。"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINES = os.path.join(ROOT, "原文", "行対応表.json")
CW = os.path.join(ROOT, "原文", "phase0_fang_crosswalk.json")
OUT = os.path.join(ROOT, "原文", "校注.json")


def find_line(rows, section, needle, startswith=None):
    for r in rows:
        if r["section"] == section and needle in r["text"] and (startswith is None or r["text"].startswith(startswith)):
            return r["line_id"]
    raise RuntimeError(f"line not found: {section} / {needle}")


def main():
    rows = json.load(open(LINES, encoding="utf-8"))["rows"]
    cw = json.load(open(CW, encoding="utf-8"))
    notes = []

    def add(line_id, section, original, reading, typ, basis, confidence, translation_note, **kw):
        n = {
            "id": f"N{len(notes)+1:03d}",
            "line_id": line_id,
            "section": section,
            "original": original,
            "reading": reading,
            "type": typ,
            "basis": basis,
            "confidence": confidence,
            "translation_note": translation_note,
        }
        n.update(kw)
        notes.append(n)

    # 坊名の異同5件（行IDは各条見出し行）
    l_zhenghu = find_line(rows, "京城門坊街隅古跡", "【正乎坊】")
    add(l_zhenghu, "京城門坊街隅古跡", "正乎坊", "正平坊", "表記異同（字形・OCR疑い）",
        "冒頭120坊名リストと唐兩京城坊考本文・唐108条目は「正平坊」。本文注にも「改平」を非とする。", "高",
        "訳文は見出し表記「正乎坊」を保持し、校注で正平坊の可能性を注記。")
    l_huitiao = find_line(rows, "京城門坊街隅古跡", "【惠調坊】")
    add(l_huitiao, "京城門坊街隅古跡", "惠調坊", "惠訓坊", "OCR疑い",
        "冒頭リスト・唐兩京城坊考本文・唐108条目は「惠訓坊」。「調」「訓」の字形類似による誤認とみられる。", "高",
        "訳文は見出し表記「惠調坊」を保持。")
    l_lin = find_line(rows, "京城門坊街隅古跡", "【臨闐坊】")
    add(l_lin, "京城門坊街隅古跡", "臨闐坊", "臨闐坊（冒頭リストは臨閣坊）", "異同（冒頭リスト側OCR疑い）",
        "各条見出し・唐兩京城坊考本文・唐108条目は「臨闐坊」。冒頭リストは「臨閣坊」。", "高",
        "訳文は見出し表記「臨闐坊」を保持。")
    l_yanfu = find_line(rows, "京城門坊街隅古跡", "【延福坊】")
    add(l_yanfu, "京城門坊街隅古跡", "延福坊", "廷福坊", "表記異同",
        "冒頭リスト・唐兩京城坊考本文・唐108条目は「廷福坊」、見出しは「延福坊」。", "中",
        "訳文は見出し表記「延福坊」を保持。要確認。")
    l_daozheng = find_line(rows, "京城門坊街隅古跡", "【道政坊】")
    add(l_daozheng, "京城門坊街隅古跡", "道政坊", "道政坊（冒頭リストは道改坊）", "異同（冒頭リスト側OCR疑い）",
        "各条見出し・唐兩京城坊考本文・唐108条目は「道政坊」。冒頭リストは「道改坊」。", "高",
        "訳文は見出し表記「道政坊」を保持。")

    # 道術坊（CBox欠落）
    l_daoshu = find_line(rows, "京城門坊街隅古跡", "半已西道術坊")
    add(l_daoshu, "京城門坊街隅古跡", "半已西道術坊。", "道術坊（見出し）", "CBox欠落",
        "他の坊見出しは【…坊】のCBox付きだが、道術坊のみ本文プレーン。坊見出し27坊の一つ。", "高",
        "訳文は道術坊として訳出。")

    # 割り注内CBox
    l_yuanji = find_line(rows, "京城門坊街隅古跡", "本曰【元吉坊】")
    add(l_yuanji, "京城門坊街隅古跡", "本曰【元吉坊】", "元吉坊は道政坊の旧名", "割り注内CBox",
        "行内割り注内のCBox。坊見出し（120坊）には数えない。", "高", "訳文でも割り注内に保持。")
    l_youyi = find_line(rows, "京城門坊街隅古跡", "隋曰【遊藝坊】")
    add(l_youyi, "京城門坊街隅古跡", "隋曰【遊藝坊】", "遊藝坊は積德坊の隋名", "割り注内CBox",
        "行内割り注内のCBox。坊見出し（120坊）には数えない。", "高", "訳文でも割り注内に保持。")

    # 冒頭リストの欠落・連結
    l_list1 = find_line(rows, "京城門坊街隅古跡", "明教、宜人", startswith="明教、宜人")
    add(l_list1, "京城門坊街隅古跡", "明教、宜人、…永通利仁…", "冒頭リストは120坊中5坊を欠き、永通・利仁が連結", "冒頭リストの乱れ",
        "冒頭リストは115名分（永通利仁を分割後）。北市・鄰德・敦厚・修義・時泰の5坊を欠く。", "高",
        "訳文は原文の連結・句読点をそのまま保持。")

    # Wikisource 生wikitext の割り注テンプレート破損（5箇所） → 行IDへ
    for needle, orig, typ, basis in [
        ("本名顯福，避中宗名改。內有中書省。", "{{*|本名顯福…東曰光範門。（閉じ }} 欠落）", "マークアップ破損（割り注の閉じ欠落）",
         "生wikitext 1873行目。整形時は行末で割り注を閉じた。文字は保持。"),
        ("在舊東華門之東北。", "文思殿。在舊東華門之東北。}}", "マークアップ破損（余分な }}）",
         "生wikitext 1891行目。対応する {{ が無い }} を除去。文字は保持。"),
        ("在莊敬殿之北。", "飛香院。在莊敬殿之北。}}", "マークアップ破損（余分な }}）",
         "生wikitext 1897行目。対応する {{ が無い }} を除去。文字は保持。"),
        ("西朝堂之南，第三橫街之北，後", "西朝堂之南，第三橫街之北，後}}", "マークアップ破損（余分な }}）",
         "生wikitext 2089行目。対応する {{ が無い }} を除去。文字は保持。"),
        ("苑內有合璧宮，", "苑內有合璧宮，{{*|（外側の閉じ }} 欠落）", "マークアップ破損（入れ子外側の閉じ欠落）",
         "生wikitext 2161行目。整形時は行末で外側の割り注を閉じた。文字は保持。"),
    ]:
        lid = find_line(rows, "唐城闕古跡", needle)
        add(lid, "唐城闕古跡", orig, "整形済み本文", typ, basis, "高", "訳文は整形後の本文に従った。")

    # Wikisource 本文の字形疑い
    l_xuangai = find_line(rows, "唐城闕古跡", "宣改殿之南")
    add(l_xuangai, "唐城闕古跡", "宣改殿之南", "宣政殿之南", "字形疑い",
        "唐兩京城坊考本文・文脈では「宣政殿」。", "中", "訳文は原文表記「宣改殿」を保持（要確認）。")
    l_luobing = find_line(rows, "唐城闕古跡", "三面臨洛冰")
    add(l_luobing, "唐城闕古跡", "三面臨洛冰", "三面臨洛水", "字形疑い",
        "「冰」は「水」の誤りとみられる。", "高", "訳文では文脈により「洛水」と訳した。")
    l_su = find_line(rows, "宋城闕古跡", "祟聖坊")
    add(l_su, "宋城闕古跡", "祟聖坊、進賢訪", "崇聖坊、進賢坊", "字形・OCR疑い",
        "「祟」は「崇」、「訪」は「坊」の誤りとみられる。", "中", "訳文は原文表記のまま保持。")

    # 欠字・ corruption
    l_que = find_line(rows, "宋城闕古跡", "今不復口門構")
    add(l_que, "宋城闕古跡", "今不復口門構，但城牆缺口口在□。", "（欠字混在）", "欠字",
        "「口」は欠字、「缺口」の口は通常語。□は欠字。訳文でもそのまま保持。", "高",
        "訳文は「今は再び口門の構造はなく、ただ城牆の缺口口が□にある」と欠字を保持。")

    # 元朝・金の記述（時代タグ分離の根拠）
    l_yuan = find_line(rows, "宋城闕古跡", "元朝皆如舊制")
    add(l_yuan, "宋城闕古跡", "元朝皆如舊制。", "元朝もみな旧制の如し", "時代記述（元）",
        "元代重編本系統とみられる根拠。時代タグは「元」として分離。", "高", "訳文もそのまま。")
    l_jin = find_line(rows, "宋城闕古跡", "金初仍宋制")
    add(l_jin, "宋城闕古跡", "金初仍宋制。", "金の初めはなお宋制に仍る", "時代記述（金）",
        "金の記述。時代タグは「金」として分離。", "高", "訳文もそのまま。")

    out = {
        "title": "河南志 校注候補（Phase 1）",
        "note": "原文は書き換えない。表記異同・OCR疑い・字形疑い・欠字・マークアップ破損等の校注候補。全件の校勘ではなく、Phase 0・Phase 1で確認した代表例。",
        "count": len(notes),
        "notes": notes,
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("notes", len(notes))
    for n in notes:
        print(n["id"], n["line_id"], n["type"], n["original"][:30])


if __name__ == "__main__":
    main()
