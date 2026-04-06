# ===================================================
# TalentLMS VTTファイル一括差替えスクリプト
#
# 機能：
#   - TalentLMS管理画面にログインして
#     各コース・レッスンの字幕ファイル（.srt）を
#     同名の.vttファイルに自動差替えする
#   - 処理済みレッスンを記録して途中から再開可能
#   - エラー発生時は最大3回リトライしてスキップ
# ===================================================

import csv
import time
import logging
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

import config

# ── ログ設定（コンソール＋ファイルに同時出力）──────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(config.BASE_DIR / "run.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)


# ===================================================
# 処理進捗の読み込み・書き込み
# ===================================================

def load_progress() -> set:
    """
    progress.csv から処理済みのレッスンIDを読み込む。
    途中で止まっても再実行すると続きから始められる。
    """
    processed = set()
    if config.LOG_FILE.exists():
        with open(config.LOG_FILE, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("status") == "done":
                    processed.add(row["lesson_id"])
    return processed


def append_progress(lesson_id: str, lesson_name: str, status: str, note: str = ""):
    """
    処理結果を progress.csv に追記する。
    status: "done" / "error" / "skip"
    """
    file_exists = config.LOG_FILE.exists()
    with open(config.LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["timestamp", "lesson_id", "lesson_name", "status", "note"])
        if not file_exists:
            writer.writeheader()  # 初回のみヘッダーを書く
        writer.writerow({
            "timestamp":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "lesson_id":   lesson_id,
            "lesson_name": lesson_name,
            "status":      status,
            "note":        note,
        })


# ===================================================
# ブラウザ操作：ログイン
# ===================================================

def login(page):
    """
    TalentLMS管理画面にログインする。
    """
    log.info(f"ログイン中: {config.LMS_URL}")
    page.goto(f"{config.LMS_URL}/index/login")
    page.wait_for_load_state("networkidle")

    # ユーザー名・パスワードを入力してログイン
    page.fill('input[name="login"]',    config.LMS_USERNAME)
    page.fill('input[name="password"]', config.LMS_PASSWORD)
    page.click('input[type="submit"]')
    page.wait_for_load_state("networkidle")

    # ログイン成功確認（管理画面URLになっているか）
    if "/dashboard" not in page.url and "/admin" not in page.url:
        raise Exception("ログイン失敗。ユーザー名・パスワードを確認してください。")
    log.info("ログイン成功")


# ===================================================
# ブラウザ操作：コース・レッスン一覧の取得
# ===================================================

def get_courses(page) -> list[dict]:
    """
    管理画面のコース一覧ページからコース情報を取得する。
    戻り値例: [{"id": "123", "name": "コース名", "url": "..."}, ...]
    """
    log.info("コース一覧を取得中...")
    page.goto(f"{config.LMS_URL}/course/index")
    page.wait_for_load_state("networkidle")

    courses = []
    # TalentLMSのコース一覧はテーブル形式で表示される
    rows = page.query_selector_all("table.table tbody tr")
    for row in rows:
        link = row.query_selector("a[href*='/course/view/id:']")
        if link:
            href    = link.get_attribute("href")
            name    = link.inner_text().strip()
            # URLからコースIDを抽出（例: /course/view/id:42）
            course_id = href.split("id:")[-1].split("/")[0]
            courses.append({"id": course_id, "name": name, "url": href})

    log.info(f"コース数: {len(courses)}件")
    return courses


def get_lessons(page, course: dict) -> list[dict]:
    """
    指定コース内のレッスン一覧を取得する。
    字幕ファイル（srt/vtt）が設定されているレッスンのみ対象とする。
    """
    page.goto(f"{config.LMS_URL}/course/view/id:{course['id']}")
    page.wait_for_load_state("networkidle")
    time.sleep(config.PAGE_WAIT_MS / 1000)

    lessons = []
    # レッスンの編集リンクを取得
    links = page.query_selector_all("a[href*='/unit/index/course_id:']")
    for link in links:
        href      = link.get_attribute("href")
        name      = link.inner_text().strip()
        lesson_id = href.split("unit_id:")[-1].split("/")[0] if "unit_id:" in href else None
        if lesson_id:
            lessons.append({"id": lesson_id, "name": name, "url": href})

    return lessons


# ===================================================
# ブラウザ操作：字幕ファイルの差替え
# ===================================================

def replace_subtitle(page, lesson: dict, vtt_path: Path) -> bool:
    """
    指定レッスンの字幕ファイルを vtt_path の VTTファイルに差替える。
    成功: True / 失敗: False
    """
    log.info(f"  差替え中: [{lesson['id']}] {lesson['name']}")
    page.goto(f"{config.LMS_URL}/unit/edit/id:{lesson['id']}")
    page.wait_for_load_state("networkidle")
    time.sleep(config.PAGE_WAIT_MS / 1000)

    # 字幕ファイルアップロード欄を探す
    subtitle_input = page.query_selector('input[type="file"][accept*="vtt"], input[type="file"][name*="subtitle"]')
    if not subtitle_input:
        log.warning(f"    字幕入力欄が見つかりません: {lesson['name']}")
        return False

    # 既存ファイルを削除（削除ボタンがある場合）
    delete_btn = page.query_selector('button[data-action="remove-subtitle"], .subtitle-remove')
    if delete_btn:
        delete_btn.click()
        page.wait_for_load_state("networkidle")

    # 新しい VTT ファイルをアップロード
    subtitle_input.set_input_files(str(vtt_path))
    time.sleep(1)

    # 保存ボタンをクリック
    save_btn = page.query_selector('button[type="submit"], input[type="submit"]')
    if not save_btn:
        log.warning(f"    保存ボタンが見つかりません: {lesson['name']}")
        return False

    save_btn.click()
    page.wait_for_load_state("networkidle")

    log.info(f"    ✅ 完了: {lesson['name']}")
    return True


# ===================================================
# リトライ付きで字幕差替えを実行
# ===================================================

def replace_with_retry(page, lesson: dict, vtt_path: Path) -> str:
    """
    replace_subtitle をリトライ付きで実行する。
    戻り値: "done" / "error" / "skip"（VTTファイルが存在しない場合）
    """
    # 対応するVTTファイルがなければスキップ
    if not vtt_path.exists():
        log.warning(f"  ⚠ VTTファイルなし（スキップ）: {vtt_path.name}")
        return "skip"

    for attempt in range(1, config.RETRY_COUNT + 1):
        try:
            success = replace_subtitle(page, lesson, vtt_path)
            if success:
                return "done"
        except PlaywrightTimeoutError:
            log.warning(f"  タイムアウト（{attempt}/{config.RETRY_COUNT}回目）: {lesson['name']}")
        except Exception as e:
            log.warning(f"  エラー（{attempt}/{config.RETRY_COUNT}回目）: {e}")

        if attempt < config.RETRY_COUNT:
            log.info(f"  {config.RETRY_WAIT_SEC}秒後にリトライします...")
            time.sleep(config.RETRY_WAIT_SEC)

    log.error(f"  ❌ 失敗（リトライ上限到達）: {lesson['name']}")
    return "error"


# ===================================================
# メイン処理
# ===================================================

def main():
    # VTTフォルダの存在確認
    if not config.VTT_DIR.exists() or not any(config.VTT_DIR.glob("*.vtt")):
        log.error(f"VTTファイルが見つかりません。{config.VTT_DIR} に .vtt ファイルを置いてください。")
        return

    # 処理済みレッスンを読み込む（再実行時に二重処理を防ぐ）
    processed_ids = load_progress()
    log.info(f"処理済みレッスン数（スキップ対象）: {len(processed_ids)}件")

    # 集計カウンター
    count = {"done": 0, "skip": 0, "error": 0, "already": 0}

    with sync_playwright() as p:
        # ブラウザを起動
        browser = p.chromium.launch(headless=config.HEADLESS)
        page    = browser.new_page()

        try:
            # ログイン
            login(page)

            # コース一覧を取得
            courses = get_courses(page)

            for course in courses:
                log.info(f"\n📚 コース処理中: {course['name']}")
                lessons = get_lessons(page, course)
                log.info(f"  レッスン数: {len(lessons)}件")

                for lesson in lessons:
                    # 処理済みならスキップ
                    if lesson["id"] in processed_ids:
                        count["already"] += 1
                        continue

                    # 同名の .vtt ファイルを探す（.srt と同じベース名）
                    vtt_path = config.VTT_DIR / f"{lesson['id']}.vtt"

                    # 差替え実行（リトライ付き）
                    status = replace_with_retry(page, lesson, vtt_path)
                    count[status] += 1
                    append_progress(lesson["id"], lesson["name"], status)

        finally:
            browser.close()

    # 処理結果サマリーを表示
    log.info("\n" + "=" * 50)
    log.info("処理完了")
    log.info(f"  ✅ 成功:       {count['done']}件")
    log.info(f"  ⚠  スキップ:  {count['skip']}件（VTTファイルなし）")
    log.info(f"  ❌ エラー:     {count['error']}件")
    log.info(f"  ⏭  処理済み:  {count['already']}件（再実行時スキップ）")
    log.info(f"  進捗ログ: {config.LOG_FILE}")
    log.info("=" * 50)


if __name__ == "__main__":
    main()
