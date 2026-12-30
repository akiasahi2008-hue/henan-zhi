# -*- coding: utf-8 -*-
"""Phase 2 T2-1: 解説カード JSON（解説/解説カード.json）を生成する。"""
from __future__ import annotations

import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "解説", "解説カード.json")
SECTIONS = ["京城門坊街隅古跡", "周城古跡", "後漢城闕古跡", "魏城闕古跡", "晉城闕古跡", "後魏城闕古跡", "隋城闕古跡", "唐城闕古跡", "宋城闕古跡"]


def esc(s):
    return html.escape(str(s), quote=True)


def load(rel):
    return json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))


def stat_box(num, label):
    return f'<div class="stat-box"><span class="stat-num">{esc(num)}</span><span class="stat-label">{esc(label)}</span></div>'


def main():
    lines = load("原文/行対応表.json")["stats"]
    trans = load("和訳/河南志_和訳.json")["stats"]
    notes = load("原文/校注.json")
    whole = load("解説/抽出_全体.json")
    tg = load("解説/GIS対応表_唐レイヤー.json")
    bg = load("解説/GIS対応表_北魏レイヤー.json")
    cross = load("原文/phase0_fang_crosswalk.json")

    sec_trans = {s["section"]: s for s in trans["sections"]}
    sec_ext = {s["section"]: s for s in whole["sections"]}
    ext_cats = whole["by_category"]
    ext_eras = whole["by_era"]
    total_lines = trans["total_lines"]
    tr_chars = trans["translation_chars"]
    orig_chars = trans["original_chars"]
    notes_count = notes["count"]

    cards = []

    def add(cid, cat, badge, title, body, row_range=None, foot=None):
        c = {"id": cid, "category": cat, "badge": badge, "title": title, "body_html": body}
        if row_range:
            c["row_range"] = row_range
        if foot:
            c["foot"] = foot
        cards.append(c)

    # ---------------- intro (3)
    add("overview", "intro", "概要", "『河南志』とは",
        '<p>宋敏求（一説）『河南志』の現存部分（現存は<strong>元河南志</strong>系）を、現代日本語訳と解説で読むページです。本文は9部構成——京城門坊街隅古跡・周城古跡・後漢城闕古跡・魏城闕古跡・晉城闕古跡・後魏城闕古跡・隋城闕古跡・唐城闕古跡・宋城闕古跡。洛陽の都城・宮殿・門・坊里・寺観・宅・池園・橋渠を時代順に記します。</p>'
        '<p>本文には金の「中京金昌府」、元の「元朝皆如舊制」などの記述があり、宋敏求原本そのままではなく、<strong>永樂大典所引の元代重編本系統</strong>とみられます。金・元の記述は時代タグ（金／元）で分離し、隋唐宋の時代別レイヤーには混入させません。</p>'
        '<p>末尾の《永樂大典》卷九五六一引元《河南志》的古代洛陽圖十四幅（作銘＝夏鼐『考古學報』1959年第2期）と圖説14篇は<strong>1959年論文・圖説は除外</strong>し、本文9部のみを対象としています。</p>'
        + '<div class="stat-grid">' + stat_box("9部", "本文の構成") + stat_box(f"{total_lines:,}行", "総行数") + stat_box(f"{tr_chars:,}字", "訳文字数") + stat_box(f"{whole['count']:,}件", "抽出項目") + '</div>',
        row_range=["L0001", "L2003"],
        foot=[{"label": "本文冒頭（京城部）", "line": "L0001"}, {"label": "末尾（宋城闕古跡）", "line": "L1795"}])

    add("howto", "intro", "読み方", "ページの読み方・色分け",
        '<p><strong>左窓</strong>は現代日本語訳（全2,003行）。行をクリック（または Enter／Space）すると、その行の<strong>原文と校注</strong>が下に開きます。行IDは <code>L0001</code>〜<code>L2003</code> で、URLの <code>#L1526</code> のように指定すると直接その行へ移動できます。</p>'
        '<p><strong>右窓</strong>は解説カード（概要・部別9・時代と抽出・GIS対応・校注/出典）。カテゴリで絞り込みでき、本文の行をクリックすると該当範囲のカードへ追従します。</p>'
        '<div class="legend-row">'
        '<span class="legend-item"><span class="orig-note">〈原文割り注〉</span>原文の割り注（茶色）</span>'
        '<span class="legend-item"><span class="tr-supp">（訳者補足）</span>訳者補足・訳補（青色）</span>'
        '<span class="legend-item"><span class="note-id">校注</span>校注候補（橙色の枠）</span>'
        '<span class="legend-item"><span class="lacuna">□</span><span class="lacuna">口口</span>欠字はそのまま表示</span>'
        '</div>'
        '<p>原文の割り注は <code>〈…〉</code> のまま訳文でも行内に保持しています。訳者による補足は <code>（…）</code> で青色表示、校注は該当行の原文下に別枠で表示し、三者を色と枠で区別しています。欠字の <strong>□</strong>（24字）と<strong>口</strong>（186字）は補読せずそのまま表示します。</p>'
        '<p>表示モードは「本文のみ／左右分割／解説のみ」、文字サイズは80〜140%で変更できます。ポータルへのパンくず、洛陽ミクロGIS・唐兩京城坊考へのリンクをヘッダーとフッターに置いています。</p>',
        foot=[{"label": "凡例と本文冒頭", "line": "L0002"}, {"label": "欠字の多い宋城闕古跡", "line": "L1985"}])

    add("text-nature", "intro", "底本の性格", "元河南志・元代重編本系統として読む",
        '<p>Wikisourceページの書誌表示は「佚名（元）」「輯者：徐松（清）」「一説為宋宋敏求著」。本文の冒頭は「以下自隋通敘至宋」とあり、京城部は隋から宋までを通叙します。</p>'
        '<p>周城古跡に「為<strong>中京金昌府</strong>，置留守司」、宋城闕古跡に「<strong>金初仍宋制</strong>。正大初，以河南為中京，改河南為金昌府」「<strong>元朝皆如舊制</strong>。但故皇城內暨水南，種□民田。城內止十四坊」とあり、金・元の記述を含みます。したがって宋敏求原本そのままではなく、<strong>永樂大典所引の元代重編本系統</strong>とみられます。</p>'
        + '<div class="stat-grid">' + stat_box("金 3件", "抽出の主時代タグ") + stat_box("元 1件", "抽出の主時代タグ") + stat_box("11区分", "時代タグ") + '</div>'
        '<p>金・元は独立した時代タグとし、隋・唐・宋の時代別レイヤーに混ぜません。金・元の記述は地図の一次史料とせず参考情報として扱います。</p>',
        foot=[{"label": "金昌府の記述（周城古跡）", "line": "L0244"}, {"label": "元朝皆如舊制（宋城闕古跡）", "line": "L1994"}])

    # ---------------- section (9)
    sec_desc = {
        "京城門坊街隅古跡": "洛陽の外郭城・街・120坊の一覧。坊名は小計27＋44＋17＋32＝120坊で、冒頭の坊名リスト・各条見出し・唐レイヤー108条目を三者突合しています。坊注に「隋有」「唐有」「今」の明記が多く、時代判定の一次根拠になります。",
        "周城古跡": "周の王城・成周下都・城門・明堂・宮寝などを記します。冒頭に金の中京金昌府の記述があり、当該行は金タグで分離しています。",
        "後漢城闕古跡": "後漢洛陽の南北宮・十二門・殿・観・池園・官署・太学・三市・都亭・里を列挙します。",
        "魏城闕古跡": "曹魏洛陽の城門十二・宮室・殿観・華林園・池・台楼などを記します。",
        "晉城闕古跡": "晋の都城十二門・宮殿・堂閣・坊里・三市・太学・池園などを記します。",
        "後魏城闕古跡": "北魏洛陽の城門・宮室・官署・里坊・四夷館・四通市・壽邱里（王子坊）などを記し、洛陽伽藍記GIS北魏レイヤーとの対応材料になります。",
        "隋城闕古跡": "隋の羅郭城・紫微城（宮城）・皇城・東城・西苑（十六院）・諸宮・漕渠などを記します。",
        "唐城闕古跡": "唐の宮城（紫微城）・上陽宮・皇城・東城・東都苑（神都苑）・洛漕諸渠を詳述します。唐レイヤー充実の主要材料です。",
        "宋城闕古跡": "五代・宋の宮城・皇城・東城を記し、金・元の記述を含みます。時代タグは五代・宋・金・元に分離しています。",
    }
    for i, sec in enumerate(SECTIONS, 1):
        st = sec_trans[sec]
        ex = sec_ext[sec]
        cats = "・".join(f"{k} {v}" for k, v in sorted(ex["by_category"].items(), key=lambda x: -x[1]))
        eras = "・".join(f"{k} {v}" for k, v in sorted(ex["by_era"].items()))
        body = (
            f'<p>{esc(sec_desc[sec])}</p>'
            + '<div class="stat-grid">'
            + stat_box(f"{st['lines']}行", f"{st['first_line_id']}–{st['last_line_id']}")
            + stat_box(f"{st['original_chars']:,}字", "原文")
            + stat_box(f"{st['translation_chars']:,}字", "訳文")
            + stat_box(f"{st['note_markers']}件", "割り注マーカー")
            + stat_box(f"{ex['count']}件", "抽出")
            + '</div>'
            + f'<p><strong>抽出内訳</strong>: {esc(cats)}</p>'
            + f'<p><strong>時代タグ（主時代）</strong>: {esc(eras)}</p>'
            + f'<p>割り注は行内保持。行クリックで原文・校注を表示します。<span class="ev-badge ev-infer">要確認</span> 抽出は機械抽出の暫定であり、明記のない時代推定を含みます。</p>'
        )
        add(f"sec-{i}", "section", f"部 {i}", f"{sec}（{st['first_line_id']}–{st['last_line_id']}）", body,
            row_range=[st["first_line_id"], st["last_line_id"]],
            foot=[{"label": f"{sec} 冒頭", "line": st["first_line_id"]}, {"label": f"{sec} 末尾", "line": st["last_line_id"]}])

    # ---------------- theme (2)
    cat_rows = "".join(f"<tr><td>{esc(k)}</td><td>{v}</td></tr>" for k, v in sorted(ext_cats.items(), key=lambda x: -x[1]))
    era_rows = "".join(f"<tr><td>{esc(k)}</td><td>{v}</td></tr>" for k, v in sorted(ext_eras.items(), key=lambda x: list(ext_eras).index(x[0])))
    add("extract", "theme", "抽出", "抽出 1,642件と時代タグ",
        '<p>本文9部から、坊・寺観・邸宅官署・宮殿・門・池園・橋渠・人物・用語の9カテゴリで <strong>1,642件</strong> を抽出しました。各項目に時代タグ（周／漢／魏／晉／北魏／隋／唐／五代／宋／金／元）、出典部、行ID、確度、根拠を付しています。</p>'
        f'<table class="stat-table"><tr><th>カテゴリ</th><th>件数</th></tr>{cat_rows}</table>'
        f'<table class="stat-table"><tr><th>主時代</th><th>件数</th></tr>{era_rows}</table>'
        '<p>時代判定は「隋有」「唐有」「今」「後唐」「梁」「晉」「漢」「周」「金初仍宋制」「中京金昌府」「元朝皆如舊制」などの本文の明記を一次根拠とします。明記のない推定は <span class="ev-badge ev-infer">要確認</span> とし、人物は宅主・碑主等からの推定抽出です。抽出は機械抽出の暫定で、文脈句の混入・重複・取りこぼしを含みます。</p>'
        '<p>1,642件の明細は <code>解説/抽出_01_…〜抽出_09_….json</code> と <code>抽出_全体.json</code> にあります。</p>',
        foot=[{"label": "京城部の120坊", "line": "L0027"}, {"label": "抽出の根拠例（隋有・唐有）", "line": "L0048"}])

    add("layers", "theme", "時代別設計", "時代別レイヤー設計と金・元の分離",
        '<p>洛陽ミクロGISへの連携は次の段階を想定しています（実装は別Issue・所有者指示）。</p>'
        '<ol class="linked-list">'
        '<li><strong>唐レイヤー充実</strong>: 河南志の唐城闕古跡・京城部坊注を出典追加し、既存416件の裏付けと未配置125件の解消を図る。</li>'
        '<li><strong>隋・五代・北宋レイヤー</strong>: 同じ坊格子上に時代別レイヤーを追加。坊数の変遷（隋103里→唐113坊→宋120坊）を表示。</li>'
        '<li><strong>漢魏レイヤー</strong>: 周・後漢・魏・晉・北魏の城闕古跡を、北魏レイヤー（洛陽伽藍記GIS）と同じ漢魏故城座標系で時代別に追加。</li>'
        '</ol>'
        '<p><strong>金・元の分離</strong>: 宋城闕古跡（および周城古跡の金昌府記述）に含まれる金・元の記述は、抽出の主時代タグを「金」「元」として分離しました。隋・唐・宋の時代別レイヤーには混入させず、金・元は地図の一次史料にしません。</p>'
        '<p><span class="ev-badge ev-infer">要確認</span> 時代タグは行単位の主時代を基本とし、同一行に複数時代が混在する場合の項目単位の精査は今後必要です。</p>',
        foot=[{"label": "隋から宋まで通叙（京城部）", "line": "L0002"}, {"label": "金の記述", "line": "L1987"}, {"label": "元の記述", "line": "L1994"}])

    # ---------------- geo (3)
    tfs = tg["fang_summary"]
    tfc = tg["facility_summary"]
    ex = tg["existing_support"]
    add("gis-tang-fang", "geo", "唐レイヤー・坊", "唐レイヤー坊120の対応",
        '<p>河南志の坊120（各条見出し。小計27＋44＋17＋32＝120）を、洛陽ミクロGIS唐レイヤーの坊108条目と突合しました。</p>'
        '<div class="stat-grid">' + stat_box(f"{tfs['total']}坊", "河南志") + stat_box(f"{tfs['対応']}", "対応") + stat_box(f"{tfs['推定同定（要確認）']}", "推定同定") + stat_box(f"{tfs['未収録']}", "未収録") + '</div>'
        '<p><strong>推定同定（要確認）5件</strong>: 正乎坊→正平坊、旌善坊→旌善口坊、崇政坊→崇改坊、惠調坊→惠訓坊、延福坊→廷福坊。坊名異同5件は校注（N001〜N005）として扱い、原文は書き換えていません。</p>'
        '<p><strong>未収録16坊</strong>: 道術坊・樂成坊・安遠坊・遊奕坊・賢相坊・懷義坊・南里坊・北里坊・承福坊・道義坊・永福坊・北市坊・鄰德坊・時邕坊・賜福坊・教善坊。唐レイヤー108条目のみの坊は嘉慶坊・洛濱坊・本固本坊・玉雞坊（4）です。</p>'
        '<p><span class="ev-badge ev-infer">要確認</span> 唐兩京城坊考本文は「坊一百十三・市三」としますが、既存唐レイヤー抽出は108件です。既存GISは読み取りのみで変更していません。</p>',
        foot=[{"label": "坊一覧の冒頭", "line": "L0027"}, {"label": "正乎坊", "line": "L0058"}, {"label": "惠調坊", "line": "L0072"}])

    add("gis-tang-facility", "geo", "唐レイヤー・施設", "唐レイヤー施設226の対応と既存541の裏付け",
        '<p>唐城闕古跡から抽出した唐時代の施設名226（重複名をまとめた名称ベース）を、洛陽ミクロGIS唐レイヤー既存541施設（配置416／未配置125）と突合しました。</p>'
        '<div class="stat-grid">' + stat_box(f"{tfc['total']}施設", "抽出した唐施設名") + stat_box(f"{tfc['対応']}", "対応") + stat_box(f"{tfc['推定同定（要確認）']}", "推定同定") + stat_box(f"{tfc['未収録']}", "未収録") + '</div>'
        '<p>推定同定（要確認）の例: 曜儀門→曜儀東門、圓璧門→圓璧南門、波閣→臨波閣、五明殿→五殿、中宗廟→中宗布廟など。いずれも要確認です。</p>'
        f'<p>既存541施設の名称が河南志本文に出現するものは <strong>{ex["name_in_henanzhi_all_sections"]}/541</strong>（全9部基準）、未配置125件では <strong>{ex["unplaced_name_in_henanzhi_all_sections"]}/125</strong>（全9部基準）。唐部のみでは {ex["name_in_henanzhi_tang_section"]}/541・{ex["unplaced_name_in_henanzhi_tang_section"]}/125 です（正規化方法の違いによりPhase 0の数値と差があります）。</p>'
        '<p>未収録106件は既存唐レイヤーにない追加材料（要確認）。既存の確定値・区域4は変更しません。<a href="../洛陽伽藍記/map/index.html" target="_blank" rel="noopener">洛陽ミクロGIS ↗</a></p>',
        foot=[{"label": "唐城闕古跡 冒頭", "line": "L1478"}, {"label": "上陽宮", "line": "L1613"}, {"label": "東都苑", "line": "L1722"}])

    bfs = bg["fang_summary"]
    bps = bg["place_summary"]
    bex = bg["existing_support"]
    add("gis-beiwei", "geo", "北魏レイヤー", "北魏レイヤー（洛陽伽藍記GIS）との対応",
        '<p>後魏城闕古跡（L0991–L1228）の抽出項目を、洛陽伽藍記GIS北魏レイヤーの里坊45・施設180と突合しました。</p>'
        '<div class="stat-grid">' + stat_box(f"{bfs['total']}里坊", f"対応{bfs['対応']}／推定{bfs['推定同定（要確認）']}／未収録{bfs['未収録']}") + stat_box(f"{bps['total']}施設", f"対応{bps['対応']}／推定{bps['推定同定（要確認）']}／未収録{bps['未収録']}") + stat_box(f"{bex['fang_name_in_henanzhi_beiwei_section']}/45", "既存里坊が後魏部に出現") + stat_box(f"{bex['place_name_in_henanzhi_beiwei_section']}/180", "既存施設が後魏部に出現") + '</div>'
        '<p>里坊の対応21・推定同定2（築宅歸正里→歸正里、宅北中甘里→中甘里）・未収録9。施設の対応34・推定同定3（司空劉騰宅→劉騰宅、太倉署→太倉、侍中侯剛宅→侯剛宅）・未収録61。</p>'
        '<p><span class="ev-badge ev-infer">要確認</span> 北魏レイヤーは洛陽伽藍記の記述に基づくため、後魏部との同名・類似は対応候補であり、位置・範囲の同一性を確定するものではありません。既存GISの位置・IDは変更していません。</p>',
        foot=[{"label": "後魏城闕古跡 冒頭", "line": "L0991"}, {"label": "永寧寺・壽邱里の記述", "line": "L1223"}])

    # ---------------- source (3)
    add("notes", "source", "校注", f"校注 {notes_count}件と欠字の扱い",
        '<p>原文を書き換えず、確認した異同・疑義を校注候補 <strong>20件</strong>（N001〜N020）として <code>原文/校注.json</code> に列記しました。該当行の原文下に橙色の枠で表示します。</p>'
        '<ul class="linked-list">'
        '<li>坊名異同5件: 正乎/正平、惠調/惠訓、臨闐/臨閣、延福/廷福、道政/道改（原文は保持）</li>'
        '<li>CBox欠落1件（道術坊）、割り注内CBox 2件（元吉坊・遊藝坊）</li>'
        '<li>Wikisource割り注テンプレート破損5箇所（文字は保持しマークアップのみ整理）</li>'
        '<li>字形疑い3件（宣改/宣政、洛冰/洛水、祟聖坊・進賢訪）、欠字1件、金・元記述2件</li>'
        '</ul>'
        '<p><strong>欠字</strong>: 本文の <strong>□ 24字</strong> と <strong>口 186字</strong>（うち欠字と判定178字、通常語5字、要確認3字）を訳文でもそのまま保持し、補読していません。連続する「口口口」もそのまま表示します。</p>'
        '<p><span class="ev-badge ev-infer">要確認</span> 校注は全件の校勘ではなく代表例です。底本確定後に本格的な校訂が必要です。</p>',
        foot=[{"label": "正乎坊（校注N001）", "line": "L0058"}, {"label": "欠字の例（宋城闕古跡）", "line": "L1985"}, {"label": "元吉坊（校注N007）", "line": "L0188"}])

    add("source", "source", "出典・底本", "出典・底本（底本未確定）",
        '<p><strong>底本は未確定</strong>です。本ページの本文・訳文は、<strong>Wikisource「河南志」revid 2631972</strong> を<strong>暫定底本</strong>として作業しました。書誌表示は「佚名（元）」「輯者：徐松（清）」「一説為宋宋敏求著」で、本文には金・元の記述があり、<strong>永樂大典所引の元代重編本系統</strong>とみられます。</p>'
        '<p><strong>標準校訂本</strong>: （清）徐松 輯、<strong>高敏点校『河南志』中華書局1994</strong>（ISBN 7-101-01044-X。北京圖書館蔵徐松鈔本を底本に藕香零拾本等で校訂）。出典欄の基準として明記します。</p>'
        '<p><strong>対校参照</strong>: 識典古籍『元河南志』CADAL01024749（[清]繆荃孫輯・[清]徐松撰、藕香零拾本系4巻）、ctext Wiki《河南志》res=310117／611867（《藕香零拾》本）。いずれも対校参照のみで、本文の原本データはWikisourceです。</p>'
        '<p><strong>範囲</strong>: 本文9部のみ（京城門坊街隅古跡〜宋城闕古跡）。序・跋・阮圖訂誤は将来拡張。末尾の作銘（夏鼐）『考古學報』1959年第2期論文「《永樂大典》卷九五六一引元《河南志》的古代洛陽圖十四幅」および圖説14篇は<strong>1959年論文・圖説は除外</strong>し、和訳対象・本文・時代別レイヤーの一次史料にしていません。</p>'
        '<p><strong>翻訳</strong>: 本ページは<strong>AI翻訳を含む</strong>独自翻訳です。既訳として愛宕元訳註『唐両京城坊攷』（東洋文庫577、平凡社、1994年）などが存在しますが、参照・転載せず独自に翻訳しました。正確な内容は原文および標準校訂本をご参照ください。</p>'
        '<p><strong>利用条件</strong>: 原資料の権利・利用条件は <code>原文/利用条件記録.md</code> を参照。<a href="../唐兩京城坊考/index.html" target="_blank" rel="noopener">唐兩京城坊考 和訳・解説 ↗</a>／<a href="../洛陽伽藍記/map/index.html" target="_blank" rel="noopener">洛陽ミクロGIS ↗</a></p>',
        foot=[{"label": "本文冒頭", "line": "L0001"}, {"label": "金の記述", "line": "L1987"}, {"label": "元の記述", "line": "L1994"}])

    add("license", "source", "ライセンス", "ライセンス・AI翻訳・免責",
        '<p>本プロジェクトで新たに作成した和訳・解説・解説カード・ページデザイン・OGP画像・スクリプトは <strong>CC BY-SA 4.0</strong>（Creative Commons Attribution-ShareAlike 4.0 International）で提供します。詳細はリポジトリの <code>LICENSE</code> を参照してください。</p>'
        '<p>原文（元河南志系テキスト）は公有領域の古典ですが、本ページの整形・句読点・割り注表示・校注候補はプロジェクトの成果物です。Wikisourceの割り注テンプレート破損5箇所は文字を保持したままマークアップのみ整理しました。</p>'
        '<p><strong>AI翻訳を含む</strong>ため、誤訳・読みの誤り・同定の誤りが含まれる可能性があります。推定同定・要確認と記した事項は確定表示ではありません。学術利用の際は必ず原文・標準校訂本（高敏点校『河南志』中華書局1994）・関連研究をご確認ください。</p>'
        '<p>底本は未確定であり、暫定底本（Wikisource revid 2631972）に基づく成果です。底本確定後、校訂・訳文の改訂が必要になる場合があります。</p>',
        foot=[{"label": "出典・底本カード", "line": "L0001"}])

    doc = {
        "title": "河南志 和訳・解説 解説カード",
        "categories": [
            {"key": "intro", "label": "概要", "css": "cat-intro"},
            {"key": "section", "label": "部別", "css": "cat-volume"},
            {"key": "theme", "label": "時代・抽出", "css": "cat-relation"},
            {"key": "geo", "label": "GIS対応", "css": "cat-geo"},
            {"key": "source", "label": "校注・出典", "css": "cat-source"},
        ],
        "banner": {
            "badge": "宋敏求（一説）『河南志』現存・元河南志系",
            "title": "洛陽の都城・宮殿・坊里を、暫定底本と独自和訳で読む",
            "desc": f"全{total_lines:,}行・訳{tr_chars:,}字・校注{notes_count}件・抽出{whole['count']:,}件。左窓は行クリックで原文と校注、右窓は部別9・時代と抽出・GIS対応（唐レイヤー／北魏レイヤー）・出典校注の解説カードです。底本未確定・Wikisource revid 2631972を暫定底本とし、AI翻訳を含みます。",
        },
        "cards": cards,
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print("cards", len(cards), "categories", [c["key"] for c in doc["categories"]])


if __name__ == "__main__":
    main()
