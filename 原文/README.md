# 原文/（Phase 0）

## 構成

```
原文/
├─ README.md（本ファイル）
├─ 利用条件記録.md
├─ 校注_要確認.md
├─ phase0_metrics.json          規模・欠字・割り注統計
├─ phase0_lacuna_audit.json     欠字スパン71件の分類監査
├─ phase0_overlap.json          重複率・時代別概数・GIS材料見積もり
├─ phase0_fang_crosswalk.json   120坊の三者突合表（JSON）
├─ phase0_fang_crosswalk.csv    同（CSV）
├─ 候補A_Wikisource/
│  ├─ raw/
│  │  ├─ 河南志_rev2631972.wikitext.txt    Wikisource生wikitext（無改変）
│  │  └─ source_meta.json                  revid・sha256・ライセンス表示抜粋など
│  ├─ 河南志_本文_整形原文.txt            本文9部（和訳対象・整形原文本文）
│  ├─ 整形原文_構造.json                  節構成・出力規則・除外範囲・マークアップ異常
│  └─ 除外_参考_考古學報1959/
│     ├─ 除外_考古學報1959_圖十四幅記事.txt  （作銘＝夏鼐、1959年。和訳対象外）
│     └─ 除外_考古學報1959_圖說14幅.txt      （圖説14篇。和訳対象外）
├─ 候補B_識典古籍_CADAL01024749/source_meta.json
├─ 候補C_ctext_310117/source_meta.json
├─ 候補D_高敏点校_中華書局1994/source_meta.json
└─ 候補E_その他/source_meta.json
```

## 整形原文の記法（`候補A_Wikisource/河南志_本文_整形原文.txt`）

- `# 部名` … Wikisourceのlevel-2見出し（本文9部）。
- `〈…〉` … `{{*|…}}` 割り注。入れ子は `〈〈…〉〉`。
- `【…】` … `{{CBox|…}}` 坊名枠。
- `{{YL|…}}` は表示文字のみ、`-{…}-` は内側の文字のみ、`'''`・`<small>`・内部リンクはマークアップ除去。
- 原文文字の置換・補訂は行わない。行頭 `:` の小結行（右…）は `:` を除いて段落として保持。
- ヘッダの `{{Header|…}}` と末尾 `{{元朝作品}}` は書誌・ライセンス表示のため除去。
- 生wikitextの割り注テンプレート破損5箇所は、文字を保持したままマークアップのみ整理した（`校注_要確認.md` §2）。

## 除外範囲

生wikitext 2513行目 `==《永樂大典》卷九五六一引元《河南志》的古代洛陽圖十四幅==` 以降（2587行末尾まで、開始文字位置55,981、8,863字）は、作銘（夏鼐）『考古學報』1959年第2期の論文と圖説14篇であり、**和訳対象・整形原文本文・時代別レイヤーの一次史料から除外**する。参考情報として `除外_参考_考古學報1959/` に別保存した（権利留意）。

## 再現手順

```powershell
python scripts/fetch_wikisource_phase0.py   # 生wikitext取得（既存rawがあればskip、--refreshで再取得）
python scripts/phase0_build_source.py       # 整形原文・構造JSON生成
python scripts/phase0_stats.py              # metrics・欠字監査JSON生成
python scripts/phase0_overlap.py            # 坊三者突合・重複率・GIS材料見積もり
python scripts/validate_phase0.py           # 検証（ERROR 0）
```

依存: Python 3.12、`requests`、`opencc`（`phase0_overlap.py`）。他プロジェクト（`../唐兩京城坊考`、`../洛陽伽藍記/map`）は**読み取りのみ**で変更しない。
