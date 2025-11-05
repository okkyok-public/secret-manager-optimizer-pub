# Secret Manager 利用ケースガイド

## 🎯 Secret Managerの利用ケース

Secret Managerは、以下の様々なGCPサービスで利用できます：

### 1. Cloud Run / Cloud Functions
- **環境変数として参照**: `--set-secrets=SECRET_NAME:secret-name:latest`
- **ファイルマウント**: `--set-secrets=/path/file:secret-name:latest`
- **コード内で直接取得**: Secret Manager APIを使用

### 2. GKE (Google Kubernetes Engine)
- **Pod Secrets**: Secret volumeとしてマウント
- **環境変数**: ConfigMapと組み合わせて使用

### 3. Cloud Scheduler
- **ジョブ設定**: Cloud FunctionやCloud Runへの引数として

### 4. App Engine
- **アプリケーション設定**: 環境変数として自動注入

### 5. Cloud Build
- **ビルド設定**: CI/CDパイプラインでの認証情報管理

### 6. Compute Engine / GCE
- **インスタンスメタデータ**: サービスアカウント経由で取得

### 7. その他のGCPサービス
- Cloud Composer（Apache Airflow）
- Dataflow
- Cloud SQL
- その他多くのマネージドサービス

## 🔍 未使用シークレットの検出ロジック

### 検出方法

1. **アクセスログによる検出**（推奨）
   - Audit Logs APIを使用
   - 最後のアクセス日時を記録
   - 90日以上アクセスがない場合を未使用と判定

2. **IAMポリシーの確認**
   - シークレットへのアクセス権限を持つエンティティを確認
   - 権限がない、または削除されたサービスのみ権限がある場合

3. **管理対象リストとの照合**
   - アクティブなサービスのリストと照合
   - リストにないシークレットを候補として検出

### 安全性の考慮

⚠️ **自動削除は行わない**理由：
- Secret Managerは重要な認証情報を保存
- 誤削除によるシステムダウンのリスクが高い
- ロールバックが困難

✅ **推奨アプローチ**：
1. 検出のみ実行（レポート出力）
2. 手動で確認
3. 確認後、手動で削除

## 📊 検出スクリプトの使用方法

```bash
# 未使用シークレットを検出（90日以上アクセスがないもの）
python detect_unused_secrets.py --project-id PROJECT_ID

# 日数を変更（例: 180日）
python detect_unused_secrets.py --project-id PROJECT_ID --unused-days 180

# 結果を確認したら、手動で削除
gcloud secrets delete SECRET_NAME --project=PROJECT_ID
```

## 🎯 理想的な運用フロー

1. **定期実行**: 月1回程度、未使用シークレットを検出
2. **レポート確認**: 検出されたシークレットをレビュー
3. **安全確認**: IAMバインディング、アクセスログを確認
4. **削除実行**: 本当に不要なことを確認してから削除

## 💡 注意点

- 開発環境の一時的なシークレットは除外リストに追加
- ドキュメント化されていない隠れた依存関係に注意
- バックアップ目的で保持しているシークレットもある
- 法律・規制上の要求で保持が義務付けられている場合もある

