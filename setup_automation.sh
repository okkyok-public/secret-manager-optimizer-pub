#!/bin/bash
# Secret Manager自動最適化システム
# Cloud Schedulerで定期実行されるスクリプト

set -e

# 設定
PROJECT_ID="${GCP_PROJECT:-your-project-id-here}"
REGION="asia-northeast1"
FUNCTION_NAME="secret-manager-optimizer"
SCHEDULER_JOB_NAME="secret-optimizer-schedule"

echo "🔧 Secret Manager自動最適化システムをセットアップ中..."

# 1. Cloud Functionsをデプロイ
echo "📦 Cloud Functionsをデプロイ中..."

# requirements.txtが存在することを確認
if [ ! -f "requirements.txt" ]; then
    echo "❌ requirements.txtが見つかりません"
    exit 1
fi

# main.pyが存在することを確認
if [ ! -f "main.py" ]; then
    echo "❌ main.pyが見つかりません"
    exit 1
fi

gcloud functions deploy $FUNCTION_NAME \
    --runtime python311 \
    --trigger-http \
    --entry-point optimize_secrets_handler \
    --memory 256MB \
    --timeout 300s \
    --region $REGION \
    --source . \
    --set-env-vars GCP_PROJECT=$PROJECT_ID

# 2. Cloud Schedulerで定期実行を設定
echo "⏰ Cloud Schedulerを設定中..."

# 既存のジョブを削除
gcloud scheduler jobs delete $SCHEDULER_JOB_NAME --location=$REGION --quiet || true

# 関数URLを取得
FUNCTION_URL=$(gcloud functions describe $FUNCTION_NAME --region=$REGION --format="value(serviceConfig.uri)")
SERVICE_ACCOUNT=$(gcloud functions describe $FUNCTION_NAME --region=$REGION --format="value(serviceConfig.serviceAccountEmail)")

# 権限を付与
gcloud run services add-iam-policy-binding $FUNCTION_NAME \
  --region=$REGION --platform=managed \
  --member=serviceAccount:$SERVICE_ACCOUNT \
  --role=roles/run.invoker >/dev/null || true

# 新しいスケジュールジョブを作成（毎日午前2時に実行）
gcloud scheduler jobs create http $SCHEDULER_JOB_NAME \
    --location=$REGION \
    --schedule="0 2 * * *" \
    --uri="$FUNCTION_URL" \
    --http-method=POST \
    --headers="Content-Type=application/json" \
    --message-body='{"action": "cleanup_and_optimize"}' \
    --oidc-service-account-email="$SERVICE_ACCOUNT" \
    --time-zone="Asia/Tokyo"

echo "✅ セットアップ完了！"
echo "📋 設定内容:"
echo "  - 関数名: $FUNCTION_NAME"
echo "  - 実行スケジュール: 毎日午前2時 (JST)"
echo "  - 実行URL: $FUNCTION_URL"
echo ""
echo "🧪 テスト実行:"
echo "  curl -X POST $FUNCTION_URL -H 'Content-Type: application/json' -d '{\"action\": \"cleanup_and_optimize\"}'"
