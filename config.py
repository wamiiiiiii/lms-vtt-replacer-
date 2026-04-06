# ===================================================
# 設定ファイル
# TalentLMSへのログイン情報とファイルパスを管理する
# ===================================================

from pathlib import Path

# ── ログイン情報 ─────────────────────────────────
# TalentLMSのサブドメイン（例: yourcompany.talentlms.com）
LMS_SUBDOMAIN = "your-subdomain"
LMS_URL       = f"https://{LMS_SUBDOMAIN}.talentlms.com"

# 管理者アカウント（環境変数推奨。ここはサンプル用に直書き）
LMS_USERNAME  = "admin@example.com"
LMS_PASSWORD  = "your-password"

# ── ファイルパス ─────────────────────────────────
BASE_DIR    = Path(__file__).parent
VTT_DIR     = BASE_DIR / "vtt_files"     # VTTファイルを置くフォルダ
LOG_FILE    = BASE_DIR / "progress.csv"  # 処理進捗ログ
ERROR_FILE  = BASE_DIR / "errors.csv"    # エラーログ

# ── 動作設定 ─────────────────────────────────────
HEADLESS       = True   # Falseにするとブラウザが画面に表示される（デバッグ用）
RETRY_COUNT    = 3      # エラー時のリトライ回数
RETRY_WAIT_SEC = 5      # リトライ前の待機秒数
PAGE_WAIT_MS   = 2000   # ページ遷移後の待機ミリ秒
