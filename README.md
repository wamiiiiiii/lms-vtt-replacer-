# TalentLMS VTTファイル一括差替えスクリプト

TalentLMSの管理画面を自動操作し、各レッスンの字幕ファイル（.srt）を
.vttファイルに一括で差し替えるPython製の自動化ツールです。

## 機能

| 機能 | 内容 |
|---|---|
| ブラウザ自動操作 | Playwright（Chromium）でTalentLMS管理画面を操作 |
| 大量処理対応 | 1,000件超のファイルを連続処理 |
| 途中再開 | 処理済みレッスンをCSV管理し、中断後も続きから再実行可能 |
| 自動リトライ | タイムアウト・エラー時に最大3回自動リトライ |
| スキップ処理 | VTTファイルが存在しないレッスンは警告してスキップ |
| ログ出力 | コンソール＋`run.log`にタイムスタンプ付きで記録 |

## ファイル構成

```
lms_vtt_replacer/
├── main.py          # メインスクリプト
├── config.py        # ログイン情報・動作設定
├── requirements.txt
├── progress.csv     # 処理進捗ログ（自動生成）
├── run.log          # 実行ログ（自動生成）
└── vtt_files/       # 差替え用VTTファイルを置くフォルダ
```

## セットアップ

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

## 設定

`config.py` を編集します。

```python
LMS_SUBDOMAIN = "yourcompany"        # サブドメイン
LMS_USERNAME  = "admin@example.com"  # 管理者メールアドレス
LMS_PASSWORD  = "your-password"      # パスワード
```

`vtt_files/` フォルダに差替え用の `.vtt` ファイルを配置します。  
ファイル名は `レッスンID.vtt` の形式（例: `123.vtt`）。

## 実行

```bash
python main.py
```

実行ログの例：
```
2026-04-07 22:00:01 [INFO] ログイン中: https://yourcompany.talentlms.com
2026-04-07 22:00:04 [INFO] ログイン成功
2026-04-07 22:00:05 [INFO] コース数: 12件
2026-04-07 22:00:06 [INFO] 📚 コース処理中: Webデザイン基礎
2026-04-07 22:00:08 [INFO]   差替え中: [101] セクション1：HTML入門
2026-04-07 22:00:11 [INFO]     ✅ 完了: セクション1：HTML入門
...
==================================================
処理完了
  ✅ 成功:       1,133件
  ⚠  スキップ:  0件（VTTファイルなし）
  ❌ エラー:     0件
  ⏭  処理済み:  0件（再実行時スキップ）
==================================================
```

## 動作確認環境

- Python 3.13+
- Playwright 1.58.0
- 対象LMS: TalentLMS（管理者権限アカウント必要）

## 拡張対応

依頼に応じて以下の追加対応が可能です：

- 処理対象コースをCSVリストで指定
- 差替え前後のファイル名マッピング対応
- TalentLMS APIを使ったより高速な実装への切り替え
- 処理完了後のSlack/メール通知
