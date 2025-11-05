# Secret Manager自動最適化システム

## 🎯 概要
全プログラムのSecret Manager使用を最適化し、コストを大幅削減する自動化システムです。

## 📁 ファイル構成

```
secret-manager-optimizer-pub/
├── main.py                      # Cloud Functionsエントリーポイント
├── optimize_secrets.py          # Secret Manager最適化メインロジック
├── cleanup_artifacts.py        # Artifact Registryの古いイメージを削除
├── cleanup_scheduler_jobs.py    # 削除済みターゲットのSchedulerジョブを検出・削除
├── detect_unused_secrets.py     # 未使用シークレットを検出
├── cost_analysis.py             # コスト分析ツール
├── detailed_cost_analyzer.py    # 詳細コスト分析ツール
├── monitor_costs.py             # コスト監視ツール
├── optimize_secrets.sh          # 最適化スクリプト（シェル版）
├── setup_automation.sh          # 自動化システムのセットアップスクリプト
├── comprehensive_optimization.sh # 包括的最適化スクリプト
├── check_failed_images.sh       # 削除失敗したイメージの確認スクリプト
├── check_image_usage.sh         # イメージ使用状況確認スクリプト
├── requirements.txt             # Python依存関係
├── README.md                    # このファイル
├── SECRET_TO_PROJECT_MAPPING.md # シークレットとプロジェクトのマッピング
├── SECRET_USAGE_GUIDE.md        # Secret Manager使用ガイド
└── secret_manager_cost_analysis.json # コスト分析結果（生成されるファイル）
```

## 🚀 主な機能

### 1. 統一的なバージョン管理
- 全シークレットのバージョン数を最小限に抑制
- 最新1-2個のバージョンのみ保持
- 古いバージョンの自動削除

### 2. キャッシュ期間の最適化
- プログラムごとに最適なTTLを設定
- アクセス頻度に応じたキャッシュ戦略
- 不要なSecret Managerアクセスを削減

### 3. 自動実行システム
- Cloud Schedulerによる定期実行
- 毎日午前2時に自動クリーンアップ
- 手動実行も可能

### 4. 未使用シークレット検出
- Audit Logsからアクセス履歴を確認
- 90日以上未使用のシークレットを検出
- 安全性のため自動削除は行わない（レポート出力のみ）

### 5. 削除済みターゲットのSchedulerジョブ検出
- 削除されたCloud Run/Cloud Functionsをターゲットにしているジョブを検出
- エラーを発生させているジョブを自動クリーンアップ
- 安全性のため自動削除は行わない（レポート出力のみ）

### 6. Artifact Registry のクリーンアップ
- Cloud Functions の古いイメージを自動検出
- 最新1-3個のみ保持して古いイメージを削除
- ストレージコストを大幅削減

## 📊 最適化設定

### 管理対象シークレット

以下のシークレットが自動最適化の対象です：
- `fitbit-refresh-token` - Fitbit API認証トークン（唯一のSecret Manager管理項目）

### プログラム別の最適化設定

| プログラム | 現在のTTL | 最適化後TTL | バージョン保持 | 推定削減率 |
|------------|-----------|-------------|----------------|------------|
| fitbit2obsidian | 6時間 | 24時間 | 1個 | 75% |
| fitbit2tgtr | 6時間 | 24時間 | 1個 | 75% |
| raindrop2obsidian | なし | 168時間 | 1個 | 90% |
| photo2dailynote | なし | 168時間 | 1個 | 90% |
| zulip2obsidian | なし | 168時間 | 1個 | 90% |

## 🔧 セットアップ手順

### 1. 自動化システムのデプロイ
```bash
cd secret-manager-optimizer-pub
chmod +x setup_automation.sh
./setup_automation.sh
```

### 2. 各プログラムの設定更新
```bash
# 最適化された環境変数を生成
python optimize_secrets.py --project-id YOUR_PROJECT_ID --generate-script

# 生成されたスクリプトを実行
chmod +x optimize_secrets.sh
./optimize_secrets.sh
```

### 3. 各プログラムの再デプロイ
各プログラムのデプロイ時に最適化された環境変数が自動適用されます。

## 💰 コスト削減効果

### 推定削減額（月額）
- **合計削減額**: 約$0.54（約80円/月）
- **管理シークレット数**: 1個（fitbit-refresh-tokenのみ）
- **バージョン削減**: 最新1個のみ保持

### 年間削減効果
- **年間削減額**: 約$6.48（約1,000円/年）
- **投資回収期間**: 即座（設定変更のみ）

## 🛠️ 使用方法

### 手動実行
```bash
# クリーンアップのみ実行
python optimize_secrets.py --project-id YOUR_PROJECT_ID --cleanup

# コスト削減効果を推定
python optimize_secrets.py --project-id YOUR_PROJECT_ID --estimate

# 最適化スクリプトを生成
python optimize_secrets.py --project-id YOUR_PROJECT_ID --generate-script

# 未使用シークレットを検出（90日以上アクセスがないもの）
python detect_unused_secrets.py --project-id YOUR_PROJECT_ID

# 未使用期間を変更（例: 180日）
python detect_unused_secrets.py --project-id YOUR_PROJECT_ID --unused-days 180

# 削除済みターゲットのCloud Schedulerジョブを検出・削除
python cleanup_scheduler_jobs.py --project-id YOUR_PROJECT_ID

# 実際に削除を実行
python cleanup_scheduler_jobs.py --project-id YOUR_PROJECT_ID --confirm

# Artifact Registry の古いイメージを削除（各関数で最新1個を保持）
python cleanup_artifacts.py --project-id YOUR_PROJECT_ID --keep-count 1 --confirm

# 現在の状態をレポート
python cleanup_artifacts.py --project-id YOUR_PROJECT_ID --report
```

### Cloud Functions経由での実行
```bash
# テスト実行
curl -X POST https://YOUR_REGION-YOUR_PROJECT.cloudfunctions.net/secret-manager-optimizer \
  -H 'Content-Type: application/json' \
  -d '{"action": "cleanup_and_optimize"}'
```

## 📈 監視とアラート

### ログ監視
```bash
# Cloud Functionsのログを確認
gcloud functions logs read secret-manager-optimizer --region=asia-northeast1

# Cloud Schedulerの実行履歴を確認
gcloud scheduler jobs describe secret-optimizer-schedule --location=asia-northeast1
```

### コスト監視
- Google Cloud Consoleの「課金」セクションでSecret Managerのコストを監視
- 予算アラートを設定してコスト増加を早期発見

## 🔒 セキュリティ考慮事項

### 最小権限の原則
- 各プログラムは必要最小限のシークレットのみアクセス
- 不要なシークレットは定期的に削除

### 監査ログ
- 全てのシークレット操作はCloud Audit Logsに記録
- 異常なアクセスパターンを監視

### 未使用シークレット検出の注意点

⚠️ **自動削除は行いません**
- 誤削除によるシステムダウンのリスクが高い
- ロールバックが困難
- 削除されたシークレットは復元できません

✅ **推奨フロー**：
1. `detect_unused_secrets.py`で検出（レポートのみ）
2. 検出結果を手動で確認
3. IAMバインディングとアクセスログを確認
4. 本当に不要であることを確認してから削除
5. 削除コマンド: `gcloud secrets delete SECRET_NAME`

🔍 **Secret Managerの利用ケース**
Secret Managerは以下の様々なGCPサービスで利用されます：
- Cloud Run / Cloud Functions
- GKE (Kubernetes)
- Cloud Scheduler
- App Engine
- Cloud Build
- Compute Engine
- その他多くのマネージドサービス

詳細は `SECRET_USAGE_GUIDE.md` を参照してください。

## 🚨 トラブルシューティング

### よくある問題

#### 1. クリーンアップが失敗する
```bash
# 権限を確認
gcloud projects get-iam-policy YOUR_PROJECT_ID

# Secret Manager APIが有効か確認
gcloud services list --enabled | grep secretmanager
```

#### 2. キャッシュが効かない
```bash
# 環境変数が正しく設定されているか確認
env | grep SECRET_MANAGER_TTL_SECONDS
```

#### 3. コストが削減されない
```bash
# 実際のバージョン数を確認
gcloud secrets versions list SECRET_NAME --limit=10
```

## 📞 サポート

問題が発生した場合は、以下の情報を含めて報告してください：
- 実行したコマンド
- エラーメッセージ
- プロジェクトID
- 実行日時
