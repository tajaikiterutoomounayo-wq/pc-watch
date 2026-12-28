#!/usr/bin/env python3
"""中古ノートPCをGemini API（Google Searchグラウンディング）で検索し、
1ファイルの index.html を生成・上書きするスクリプト。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")
DEFAULT_MODEL = "gemini-helium"
MAX_ITEMS = 5
OUTPUT_PATH = Path(__file__).resolve().parent / "index.html"

VALID_BADGE_TYPES = {"main", "near"}
VALID_CHIP_STATUSES = {"ok", "ng", "warn"}

SEARCH_PROMPT_TEMPLATE = """\
現在日時（日本時間）: {checked_at}

メルカリ・ヤフオク・ラクマ・国内の中古PCショップ（楽天市場・Yahoo!ショッピング・PCショップ公式通販等）を対象に、Google検索を使って直近12時間以内の新着や現在販売中の在庫から、以下の条件に合う中古ノートPCを探してください。

【必須条件】
・メモリ：16GB以上
・ストレージ：SSD 512GB以上
・Office：正規Office付きが明記されていること（LibreOffice/WPS等の互換ソフト、出所不明なOffice、ライセンスキーのみ販売等は除外）
・バッテリー：残量・状態・稼働時間などが明記されていること

【優先条件】
・価格：3万円台（4万円台前半でも状態や保証が良ければ「惜しい」枠として含める）

【選定ルール】
・実際に検索で見つかり、出品URLが確認できる候補のみを最大5件までピックアップしてください。架空の商品や推測URLは絶対に出さないでください。
・すべての必須条件＋価格帯を満たす直近12時間以内の新着が見つからない場合は、`has_exact_match` を `false` にし、`notice_note` に検索結果の補足（例：フリマサイトの個別ページ取得制限や、参考として「惜しい」在庫を掲載した旨）を簡潔に書いてください。
・条件に完全一致する新着がない場合でも、現在販売中で条件に近い「惜しい」候補があれば `items` に含めて構いません（完全になければ `items` は空配列 `[]`）。
・編集・削除ボタンや1kg以下の重量比較に関する項目は含めないでください。

【出力形式】
必ず以下のJSON形式のみを ```json ... ``` コードブロックで返してください。他の説明文は不要です。

```json
{{
  "has_exact_match": true,
  "notice_title": "直近12時間で条件に一致する新着はありませんでした",
  "notice_note": "",
  "items": [
    {{
      "badge_type": "main",
      "badge_label": "本命",
      "title": "商品名（型番）",
      "price": "38,800円",
      "sub": "送料込み・サイト名・ショップ/出品者名・{checked_date}確認",
      "chips": [
        {{"status": "ok", "label": "〇 16GB以上"}},
        {{"status": "ok", "label": "〇 512GB"}},
        {{"status": "ok", "label": "〇 正規Office"}},
        {{"status": "ok", "label": "〇 バッテリー明記"}},
        {{"status": "ok", "label": "〇 3万円台"}}
      ],
      "cpu": "Core i5-1135G7",
      "memory_ssd": "16GB / 512GB",
      "screen": "13.3型 FHD",
      "condition_warranty": "Bランク・90日保証",
      "office": "正規Officeの記載内容",
      "battery": "残量・稼働時間の記載内容",
      "note": "購入前に出品者へ確認すべき点や所感",
      "url": "https://example.com/item/123"
    }}
  ]
}}
```

フィールド規約:
- `badge_type`: 本命は `"main"`、惜しい・要確認は `"near"`
- `badge_label`: `"本命"` または `"惜しい"`
- `chips[].status`: 条件達成は `"ok"`、未達は `"ng"`、要確認は `"warn"`
- `url`: 実際の出品ページの `http://` または `https://` URL
"""

HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>中古PCウォッチ結果</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Hiragino Kaku Gothic ProN", sans-serif; background: #f3f4f6; color: #1f2937; margin: 0; padding: 20px; }}
  .wrap {{ max-width: 820px; margin: 0 auto; }}
  .page-head {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 16px; }}
  .page-head h1 {{ font-size: 20px; margin: 0; }}
  .page-head span {{ font-size: 13px; color: #6b7280; }}
  .card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 14px; padding: 20px; margin-bottom: 16px; box-shadow: 0 2px 6px rgba(0,0,0,0.04); }}
  .top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }}
  .title-area {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .badge {{ font-size: 12px; font-weight: 700; padding: 3px 10px; border-radius: 999px; color: #fff; }}
  .badge.main {{ background: #047857; }}
  .badge.near {{ background: #d97706; }}
  .title {{ font-size: 18px; font-weight: 700; margin: 0; }}
  .price {{ font-size: 22px; font-weight: 800; color: #111827; white-space: nowrap; }}
  .sub {{ font-size: 13px; color: #6b7280; margin: 6px 0 12px; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }}
  .chip {{ font-size: 12px; padding: 3px 10px; border-radius: 999px; font-weight: 600; }}
  .chip.ok {{ background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }}
  .chip.ng {{ background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }}
  .chip.warn {{ background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }}
  .specs {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; background: #f9fafb; border-radius: 10px; padding: 12px; margin-bottom: 14px; }}
  .spec-label {{ font-size: 11px; color: #6b7280; margin-bottom: 2px; }}
  .spec-val {{ font-size: 13px; font-weight: 600; color: #111827; }}
  .details {{ font-size: 13px; line-height: 1.6; color: #374151; margin-bottom: 14px; }}
  .details div {{ margin-bottom: 4px; }}
  .note {{ background: #f3f4f6; padding: 10px 12px; border-radius: 8px; font-size: 13px; color: #374151; margin-top: 8px; }}
  .btn {{ display: inline-block; background: #111827; color: #fff; text-decoration: none; font-size: 13px; font-weight: 600; padding: 9px 16px; border-radius: 8px; }}
  .btn:hover {{ background: #374151; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="page-head">
    <h1>中古PCウォッチ結果</h1>
    <span>確認日時：{checked_at}</span>
  </div>
{cards_html}
</div>
</body>
</html>
"""


def esc(value: Any) -> str:
    """HTML特殊文字を安全にエスケープする。"""
    return html.escape("" if value is None else str(value), quote=True)


def sanitize_url(raw_url: Any) -> str:
    """http/https スキームのURLのみを許可して返す。"""
    if not isinstance(raw_url, str):
        return ""
    candidate = raw_url.strip()
    parsed = urlparse(candidate)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return candidate
    return ""


def extract_json_payload(text: str) -> dict[str, Any]:
    """モデル出力からJSONオブジェクトを抽出してパースする。"""
    stripped = text.strip()
    fenced_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, flags=re.DOTALL)
    candidates: list[str] = []
    if fenced_match:
        candidates.append(fenced_match.group(1))
    candidates.append(stripped)

    first_brace = stripped.find("{")
    last_brace = stripped.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidates.append(stripped[first_brace : last_brace + 1])

    last_error: Exception | None = None
    for candidate in candidates:
        try:
            data = json.loads(candidate)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError as exc:
            last_error = exc

    raise ValueError(f"JSONのパースに失敗しました: {last_error}")


def render_notice_card(title: str, note: str) -> str:
    note_block = f'\n      <div class="note">{esc(note)}</div>' if note.strip() else ""
    return (
        '\n  <div class="card">\n'
        '    <div class="details" style="margin-bottom: 0;">\n'
        f"      <strong>{esc(title)}</strong>{note_block}\n"
        "    </div>\n"
        "  </div>"
    )


def render_item_card(item: dict[str, Any]) -> str:
    badge_type = item.get("badge_type", "near")
    if badge_type not in VALID_BADGE_TYPES:
        badge_type = "near"
    badge_label = item.get("badge_label") or ("本命" if badge_type == "main" else "惜しい")

    chips_html_parts: list[str] = []
    for chip in item.get("chips") or []:
        if not isinstance(chip, dict):
            continue
        status = chip.get("status", "warn")
        if status not in VALID_CHIP_STATUSES:
            status = "warn"
        label = str(chip.get("label", "")).strip()
        if label:
            chips_html_parts.append(f'      <span class="chip {status}">{esc(label)}</span>')
    chips_block = "\n".join(chips_html_parts)

    note_text = str(item.get("note", "")).strip()
    note_html = f'\n      <div class="note">{esc(note_text)}</div>' if note_text else ""

    safe_url = sanitize_url(item.get("url"))
    btn_html = (
        f'\n    <a class="btn" href="{esc(safe_url)}" target="_blank" rel="noopener">出品ページを見る ↗</a>'
        if safe_url
        else ""
    )

    return (
        '\n  <div class="card">\n'
        '    <div class="top">\n'
        '      <div class="title-area">\n'
        f'        <span class="badge {badge_type}">{esc(badge_label)}</span>\n'
        f'        <h2 class="title">{esc(item.get("title", "名称不明"))}</h2>\n'
        "      </div>\n"
        f'      <div class="price">{esc(item.get("price", "価格要確認"))}</div>\n'
        "    </div>\n"
        f'    <div class="sub">{esc(item.get("sub", ""))}</div>\n'
        '    <div class="chips">\n'
        f"{chips_block}\n"
        "    </div>\n"
        '    <div class="specs">\n'
        f'      <div><div class="spec-label">CPU</div><div class="spec-val">{esc(item.get("cpu", "記載なし"))}</div></div>\n'
        f'      <div><div class="spec-label">メモリ / SSD</div><div class="spec-val">{esc(item.get("memory_ssd", "記載なし"))}</div></div>\n'
        f'      <div><div class="spec-label">画面</div><div class="spec-val">{esc(item.get("screen", "記載なし"))}</div></div>\n'
        f'      <div><div class="spec-label">状態・保証</div><div class="spec-val">{esc(item.get("condition_warranty", "記載なし"))}</div></div>\n'
        "    </div>\n"
        '    <div class="details">\n'
        f'      <div><strong>Office：</strong>{esc(item.get("office", "記載なし"))}</div>\n'
        f'      <div><strong>バッテリー：</strong>{esc(item.get("battery", "記載なし"))}</div>'
        f"{note_html}\n"
        "    </div>"
        f"{btn_html}\n"
        "  </div>"
    )


def render_html(payload: dict[str, Any], checked_at: str) -> str:
    raw_items = payload.get("items")
    items = [item for item in (raw_items or []) if isinstance(item, dict)][:MAX_ITEMS]
    has_exact_match = bool(payload.get("has_exact_match", bool(items)))

    cards: list[str] = []
    if not has_exact_match or not items:
        notice_title = (
            str(payload.get("notice_title", "")).strip()
            or "直近12時間で条件に一致する新着はありませんでした"
        )
        notice_note = str(payload.get("notice_note", "")).strip()
        cards.append(render_notice_card(notice_title, notice_note))

    for item in items:
        cards.append(render_item_card(item))

    return HTML_TEMPLATE.format(
        checked_at=esc(checked_at),
        cards_html="\n".join(cards),
    )


def query_gemini_with_search(prompt: str, api_key: str, model: str) -> str:
    """Google GenAI SDK で Google Search グラウンディング付き検索を実行する。"""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    # 最新の Interactions API が利用可能な場合は優先使用し、未対応環境では generate_content へフォールバック
    if hasattr(client, "interactions"):
        try:
            interaction = client.interactions.create(
                model=model,
                input=prompt,
                tools=[{"type": "google_search"}],
            )
            output_text = getattr(interaction, "output_text", None)
            if output_text:
                return output_text
        except Exception as exc:
            print(f"[info] interactions API fallback to generate_content: {exc}", file=sys.stderr)

    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.2,
        ),
    )
    text = getattr(response, "text", None)
    if not text:
        raise RuntimeError("Gemini API から空のレスポンスが返されました。")
    return text


def run_update(output_path: Path, model: str, input_json: Path | None = None) -> None:
    now_jst = datetime.now(JST)
    checked_at = now_jst.strftime("%Y-%m-%d %H:%M")
    checked_date = now_jst.strftime("%Y-%m-%d")

    if input_json is not None:
        payload = json.loads(input_json.read_text(encoding="utf-8"))
    else:
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise SystemExit("エラー: 環境変数 GEMINI_API_KEY が設定されていません。")
        prompt = SEARCH_PROMPT_TEMPLATE.format(
            checked_at=checked_at,
            checked_date=checked_date,
        )
        raw_text = query_gemini_with_search(prompt=prompt, api_key=api_key, model=model)
        payload = extract_json_payload(raw_text)

    rendered = render_html(payload=payload, checked_at=checked_at)
    output_path.write_text(rendered, encoding="utf-8")
    print(f"Updated {output_path} ({checked_at}, items={len(payload.get('items') or [])})")


def main() -> None:
    parser = argparse.ArgumentParser(description="中古PCウォッチ結果を更新します。")
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_PATH,
        help="出力先HTMLファイルパス（デフォルト: index.html）",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL),
        help=f"使用するGeminiモデルID（デフォルト: {DEFAULT_MODEL}）",
    )
    parser.add_argument(
        "--from-json",
        type=Path,
        default=None,
        help="ローカルテスト用: APIを呼ばず指定JSONファイルからHTMLを生成する",
    )
    args = parser.parse_args()
    run_update(output_path=args.output, model=args.model, input_json=args.from_json)


if __name__ == "__main__":
    main()
