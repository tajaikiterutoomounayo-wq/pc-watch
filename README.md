# 中古PCウォッチ（GitHub Actions + Gemini API + GitHub Pages）

12時間おき（日本時間の毎日 **9:00** と **21:00**）に Gemini API（Google Search グラウンディング）で中古ノートPCを検索し、`index.html` を自動更新して GitHub Pages に公開する仕組みです。

## 検索条件
- **対象**：メルカリ・ヤフオク・ラクマ・国内の中古PCショップ
- **必須条件**：メモリ 16GB以上 / SSD 512GB以上 / 正規Office明記 / バッテリー状態・残量・稼働時間明記
- **優先条件**：3万円台（4万円台前半でも状態・保証が良ければ「惜しい」枠で掲載）
- **最大件数**：5件（該当なしの場合はその旨を表示）

## ファイル構成
- `update.py`：Gemini API で検索し、1ファイル形式の `index.html` を生成・上書き
- `.github/workflows/watch.yml`：毎日 9:00 / 21:00 JST の定期実行および手動実行（`workflow_dispatch`）
- `requirements.txt`：Python 依存パッケージ（`google-genai`）
- `index.html`：GitHub Pages で公開されるウォッチ結果ページ

## GitHub上のセットアップチェックリスト
1. **APIキー登録**：`Settings` > `Secrets and variables` > `Actions` > `New repository secret` で `GEMINI_API_KEY` を登録
2. **Actions書き込み権限**：`Settings` > `Actions` > `General` > `Workflow permissions` で `Read and write permissions` を有効化（ワークフロー内でも `permissions: contents: write` を指定済み）
3. **GitHub Pages有効化**：`Settings` > `Pages` > `Branch` を `main` / `/ (root)` に設定して保存
4. **動作確認**：`Actions` タブ > `Update Used PC Watch` > `Run workflow` で手動テスト実行
