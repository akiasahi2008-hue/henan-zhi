# 河南志 Phase 2 報告（T2-1〜T2-2）

- 実行日: 2026-12-30
- 実装: OpenCode + DeepSeek
- Issue #3 に「着手」コメント済み
- Phase 1成果物: commit・push 済み（`b1020d19963e2012384a876d8e01a96cae48ceb4`）
- Phase 2成果物: Issue #3 公開指示により commit・push・FTP公開済み（commitハッシュ・公開後検証は Issue #3 の公開完了報告を参照）
- FTPアップロード: ホワイトリスト2ファイル（`index.html`・`ogp.png`）を `/public_html/hobby/史書/河南志` にアップロード済み。ポータル・既存プロジェクトは読み取り専用で、変更していない。

---

## T2-1. 和訳・解説ページ実装

### 生成物

- `和訳/index.html`（単一HTML、CSS/JS内蔵、**1,347,244 bytes**）
- `解説/解説カード.json`（20枚・5カテゴリ）
- `assets/ogp.png`（OGP画像 1200×630、97,457 bytes）
- `assets/page.css` / `assets/custom.css`（既存プロジェクトと同系統の共通CSS＋河南志固有スタイル）
- `assets/screenshot_01_全体.png` 〜 `screenshot_04_GIS.png`
- `LICENSE`
- スクリプト: `scripts/build_cards.py`、`scripts/build_page.py`、`scripts/build_ogp.py`、`scripts/validate.py`、`scripts/ftp_upload_henanzhi.py`

### 左窓（本文）

- **全2,003行**（行ID `L0001`〜`L2003`、各 `id="L####"` が行アンカー）
- 翻訳対象 **2,003行**（現代日本語訳、未訳0行）、訳文 **66,733字**、原文表示 **46,681字**
- 部見出し9行（`data-kind="h2"`）＋本文1,994行。9部（京城門坊街隅古跡〜宋城闕古跡）を切替表示
- 行クリック（Enter／Space対応）で**原文と校注**を開閉。`#L0001`〜`#L2003` で直接遷移可能（他部の行へは自動で部切替）
- **色分け**:
  - 原文割り注 `〈…〉` → 茶色（`.orig-note`、行内保持。原文・訳文とも）
  - 訳者補足 `（…）` → 青色（`.tr-supp`、8行で表示）
  - 校注 **20件**（`N001`〜`N020`）→ 該当行の原文下に橙色の枠（`.note-line`）
  - 欠字 `□` 24字・`口` 186字（連続口を含む）→ 赤系の `.lacuna` 表示。原文・訳文とも**文字はそのまま保持**
  - 坊名枠 `【…】` → `.cbox`（121個）
- 部切替（select・前後ボタン）、部目次（9部）、部ジャンプselect、文字サイズ（A−／A＋・スライダー80〜140%）、表示モード（本文のみ・左右分割・解説のみ）、左右リサイザー、追従ON/OFF
- ポータルへのパンくず `← 史書ポータルへ戻る`、**洛陽ミクロGIS**・**唐兩京城坊考 和訳・解説**へのリンク（ヘッダー・フッター・カード）
- ローカルで `/和訳/` 配下から開いた場合も、ポータル・GIS・唐兩京城坊考リンクが正しく解決するよう `DUAL_LINK_JS` を実装

### 右窓（解説カード 20枚・5カテゴリ）

- カテゴリ: 概要3枚／部別9枚／時代・抽出2枚／GIS対応3枚／校注・出典3枚
- 主な内容:
  - 概要『河南志』とは（9部・2,003行・66,733字・抽出1,642件）、読み方・色分け、底本の性格（金・元記述、元代重編本系統）
  - 部別9枚: 各部の行範囲・行数・原文/訳文字数・割り注数・抽出件数・内訳・時代タグ
  - 時代・抽出: 抽出 **1,642件**（カテゴリ表・11時代タグ表・明記根拠・要確認）、時代別レイヤー設計（唐／隋・五代・北宋／漢魏、金・元の分離）
  - GIS対応: **唐レイヤー坊120**（対応99／推定同定5／未収録16）、**唐レイヤー施設226**（対応110／推定同定10／未収録106、既存541の裏付け330/541・未配置100/125）、**北魏レイヤー坊32**（対応21／推定同定2／未収録9）・**北魏レイヤー施設98**（対応34／推定同定3／未収録61）
  - 校注・出典: 校注20件・欠字の扱い、出典・底本（**底本未確定**／Wikisource revid 2631972 暫定底本／高敏点校 中華書局1994／永樂大典所引の元代重編本系統／1959年論文・圖説は除外／AI翻訳を含む／独自翻訳）、ライセンス（CC BY-SA 4.0）
- 推定同定・未収録・異同等は「要確認」と明記し、確定表示していない。

---

## T2-2. OGP / canonical / noscript / LICENSE / validate / FTP dry-run

- **OGP/Twitter**: `og:type`・`og:title`・`og:description`・`og:url`・`og:image`（1200×630）・`og:image:width/height`・`og:site_name`・`og:locale`、`twitter:card=summary_large_image`・title・description・image を出力
- **canonical**: `https://aki-asahi.com/hobby/史書/河南志/index.html`
- **noscript**: JavaScript無効時も和訳・原文・校注・解説カードが読める旨と、本文9部・全2,003行（全て翻訳対象）、1959年論文・圖説は対象外である旨を表示
- **LICENSE**: `LICENSE` を作成。CC BY-SA 4.0、底本未確定、Wikisource revid 2631972 暫定底本、高敏点校・中華書局1994、永樂大典所引の元代重編本系統、1959年論文・圖説は除外、AI翻訳を含む独自翻訳、既訳（愛宕元訳註）の存在、利用条件の留保を明記
- **OGP画像**: `assets/ogp.png`（1200×630 PNG、97,457 bytes）
- **validate**: `python scripts/validate.py` → **checks=166 errors=0**
  - 検証項目: 単一HTML（外部CSS/JSなし）、meta/OGP/canonical/noscript、行アンカー2,003連番、部別行数、翻訳対象2,003、原文照合（代表行）、`orig-note`・`tr-supp`・`cbox`・`lacuna` の色分け要素、校注20件（N001〜N020）、解説カード20枚・部別9枚・必須語（1,642・120・226・32・98・99・110・21・34・要確認・推定同定・底本未確定・Wikisource・revid 2631972・暫定底本・高敏点校・中華書局1994・永樂大典・元代重編本系統・1959年論文・圖説は除外・AI翻訳を含む・独自翻訳・CC BY-SA 4.0・唐兩京城坊考・洛陽ミクロGIS・愛宕元）、操作UI、ポータル・GISリンク、行ジャンプ先実在、LICENSE、OGP画像サイズ、FTPスクリプトのホワイトリスト・dry-run・認証情報非直書き
- **ブラウザ動作確認**（ローカルファイルをブラウザで開いて確認）:
  - コンソールエラー **0**
  - 行数 **2,003**、カード数 **20**、校注 **20**、部別カード **9**
  - 行クリックで原文・校注表示（例: `L1524` で校注N015表示、`L1985` で欠字と校注N018表示）
  - ハッシュ遷移（`#L1985` で宋城闕古跡へ自動切替、`#L1529` で唐城闕古跡へ自動切替）
  - カテゴリ絞り込み（GIS対応3枚、校注・出典3枚、すべて20枚）
  - 表示モード切替（解説のみ→左右分割）
  - スクリーンショット: `assets/screenshot_01_全体.png`（初期表示）、`screenshot_02_行原文.png`（行クリックで原文・校注N015）、`screenshot_03_出典ライセンス.png`（出典・底本カード）、`screenshot_04_GIS.png`（唐レイヤー施設カード）

### FTP dry-run 結果（公開指示により本番アップロード実施済み。公開後検証は Issue #3 参照）

- 宛先ルート: `/public_html/hobby/史書/河南志`
- 対象: ホワイトリスト2件のみ
  - `index.html` ← `和訳/index.html`（1,347,244 bytes）
    - SHA-256: `c02fae6696019669cb51fe9e21ba94cfcc7c2d5f05074273d2769816acf47a68`
  - `ogp.png` ← `assets/ogp.png`（97,457 bytes）
    - SHA-256: `c750012469aaab68b757d82346a35d13d75c69016537a6e635a4cbf0c119a5bd`
- 合計: 1,444,701 bytes
- FTP接続: なし（dry-run）。認証情報（環境変数）: 設定あり（値は表示していません）。

---

## 報告形式チェック

- タスク番号: T2-1、T2-2
- 変更・作成ファイル: `和訳/index.html`、`解説/解説カード.json`、`assets/page.css`、`assets/custom.css`、`assets/ogp.png`、`assets/screenshot_*.png`、`LICENSE`、`scripts/build_cards.py`、`scripts/build_page.py`、`scripts/build_ogp.py`、`scripts/validate.py`、`scripts/ftp_upload_henanzhi.py`、`PHASE2_REPORT.md`
- 件数（根拠）: 行2,003（行対応表.json）／訳了2,003・訳文66,733字（和訳JSON）／校注20件（校注.json）／抽出1,642件（抽出_全体.json）／解説カード20枚（解説カード.json）／validate 166 checks・0 errors
- 検証結果とエラー数: validate エラー0、ブラウザコンソールエラー0、FTP dry-run 成功（接続なし）
- 未解決事項: 所有者によるPhase 2成果物の確認・commit/push判断、FTP本番アップロードは所有者指示後。底本は未確定（Wikisource revid 2631972を暫定底本）。訳文・抽出は要確認を含む暫定であり、Muse・所有者の校閲が必要。洛陽ミクロGISへの唐レイヤー・北魏レイヤー反映は別Issue。
