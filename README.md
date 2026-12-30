# 河南志 和訳・解説＋洛陽地図連携プロジェクト

宋敏求（一説）『河南志』現存部分（現存は『元河南志』系）の和訳・解説ページ作成と、洛陽ミクロGISへの連携に向けたプロジェクトです。

- 公開予定URL: https://aki-asahi.com/hobby/史書/河南志/index.html
- FTP先予定: `/public_html/hobby/史書/河南志`
- リポジトリ: https://github.com/akiasahi2008-hue/henan-zhi
- 運用: `AGENTS.md`（役割・絶対ルール）、`DESIGN.md`（設計）、`TASKS.md`（工程）

## 現在の状態（Phase 0 / Phase 1）

- **Phase 0 実施済み・commit/push 済み**（`cfc35df48aecf666e1042230b4c90a66f9502eb8`）。詳細は `PHASE0_REPORT.md`。
- **Phase 1（行分割・全訳・抽出・GIS対応表）実施済み・commit/push 済み**（Issue #3 指示による。ハッシュは Issue #3 コメント参照）。詳細は `PHASE1_REPORT.md`。
- 初回push済み: `589444acfc86891c7d1c9e1b50a05d5f4ae44afb`（`AGENTS.md` / `DESIGN.md` / `TASKS.md` の3ファイルのみ、`main`）。
- 底本は**未確定**。候補比較と暫定候補（Wikisource revid 2631972）の整形原文・数値根拠を `PHASE0_REPORT.md` にまとめた。利用条件は `原文/利用条件記録.md`、要確認は `原文/校注_要確認.md`。
- **Phase 2（和訳・解説ページ実装）実施済み・commit/push・FTP公開済み**（Issue #3 公開指示による。ハッシュは Issue #3 公開完了報告参照）。公開URL: https://aki-asahi.com/hobby/史書/河南志/index.html

## 重要な注記

- **既訳の存在**: 愛宕元訳註『唐両京城坊攷』など既訳・先行研究がある場合は明記し、訳文は写さず独自に翻訳する。
- **原文表記**: 原文の文字・異体字・欠字（□および口）・誤記らしき箇所を書き換えない。異同・疑義は校注候補に列記する。
- **時代タグ**: 周／漢／魏／晉／北魏／隋／唐／五代／宋／金／元。本文の明記を根拠とし、根拠のない推定は「要確認」とする。
- **底本の性格**: 本文に金の中京金昌府・元朝皆如舊制などの記述があり、宋敏求原本そのままではなく、永樂大典所引の元代重編本系統とみられる。底本の最終決定は所有者判断（未確定）。
- **末尾の現代論文は除外**: Wikisource末尾の「《永樂大典》卷九五六一引元《河南志》的古代洛陽圖十四幅」以降は作銘（夏鼐）『考古學報』1959年第2期の論文・圖説であり、和訳対象・整形原文本文・時代別レイヤーの一次史料から除外（参考情報として別保存）。
- **読み取り専用**: ポータル（`../史書.html`）と他プロジェクト（`../洛陽伽藍記`、`../唐兩京城坊考` 等）は読み取り専用。Phase 0では変更していない。
- **認証情報**: ファイル・Issue・ログに書かない。FTP認証は環境変数方式のみ。
- **公開承認**: commit/push・FTPは所有者の指示後のみ（指示書3ファイルの初回pushのみ許可済み）。

## フォルダ構成

```
河南志/
├─ AGENTS.md / DESIGN.md / TASKS.md   運用・設計・工程（初回push済み）
├─ README.md                          本ファイル
├─ PHASE0_REPORT.md                   Phase 0 調査報告
├─ .gitignore
├─ 原文/                              候補比較・整形原文・統計・校注候補（Phase 0成果物）
│  ├─ README.md / 利用条件記録.md / 校注_要確認.md
│  ├─ phase0_metrics.json / phase0_lacuna_audit.json
│  ├─ phase0_overlap.json
│  ├─ phase0_fang_crosswalk.json / .csv
│  ├─ 候補A_Wikisource/               生wikitext・本文9部の整形原文・除外参考
│  ├─ 候補B_識典古籍_CADAL01024749/
│  ├─ 候補C_ctext_310117/
│  ├─ 候補D_高敏点校_中華書局1994/
│  └─ 候補E_その他/
├─ 和訳/                              Phase 1 以降（現在 .gitkeep のみ）
├─ 解説/                              Phase 1 以降（現在 .gitkeep のみ）
├─ scripts/                           Phase 0 取得・整形・統計・重複率・検証
└─ assets/                            画像等（現在 .gitkeep のみ）
```

## Phase 0 の主要数値（候補A Wikisource・本文9部）

| 項目 | 数値 |
|---|---:|
| 部（level-2見出し） | 9部 |
| 段落数 | 1,232 |
| 文字数（空白・挿入マーカー除く） | 44,638 |
| うち割り注を除く本文 | 10,999 |
| 漢字（割り注含む） | 36,519 |
| 割り注（`{{*|…}}`） | 867（全体では899） |
| 坊名枠 CBox | 121（見出し119＋注内2） |
| 欠字 □ | 24字 |
| 欠字 口（文脈判定後） | 178字（要確認3字は別） |
| 確定欠字数 | 202字 |
| 除外範囲（1959年論文・圖説） | 生wikitext 2513行目以降・8,863字 |

## スクリプト

```powershell
python scripts/fetch_wikisource_phase0.py   # 生wikitext取得
python scripts/phase0_build_source.py       # 整形原文・構造JSON
python scripts/phase0_stats.py              # 規模・欠字・割り注統計
python scripts/phase0_overlap.py            # 坊三者突合・重複率・GIS見積もり
python scripts/validate_phase0.py           # 検証（ERROR 0）
```

依存: Python 3.12、`requests`、`opencc`。
