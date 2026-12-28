# 中古PCウォッチ（Antigravity 定期実行 + GitHub Pages）

12時間おき（日本時間の毎日 **9:00** と **21:00**）に Antigravity のスケジュール機能で中古ノートPCを検索し、`index.html` を自動更新して GitHub Pages に公開する仕組みです。

- **公開URL（固定）**：https://tajaikiterutoomounayo-wq.github.io/pc-watch/

## 検索条件
- **対象**：メルカリ・ヤフオク・ラクマ・国内の中古PCショップ（楽天市場・Yahoo!ショッピング・専門店等）
- **必須条件**：メモリ 16GB以上 / SSD 512GB以上 / 正規Office明記（互換ソフト・出所不明Officeは除外） / バッテリー残量・状態・稼働時間明記
- **優先条件**：3万円台（4万円台前半でも状態・保証が良ければ「惜しい」枠で掲載）
- **最大件数**：5件（該当なしの場合はその旨を表示）

## ファイル構成
- `update.py`：検索結果JSON（`--from-json`）または Gemini API から1ファイル形式の `index.html` を生成・上書き
- `index.html`：GitHub Pages で公開されるウォッチ結果ページ
- `.github/workflows/watch.yml`：手動テスト用（定期実行は停止済み）
- `requirements.txt`：Gemini API 手動実行時の依存パッケージ
