#!/bin/bash
PROJECT_ID="${GCP_PROJECT:-your-project-id-here}"
REGION="asia-northeast1"

echo "🔍 削除失敗したイメージが使用中か確認中..."
echo ""

# 失敗したイメージのURL（例）
# 実際のイメージハッシュに置き換えて使用してください
FAILED_IMAGES=(
  "asia-northeast1-docker.pkg.dev/${PROJECT_ID}/gcf-artifacts/your-function-name@sha256:example-hash-here"
  "asia-northeast1-docker.pkg.dev/${PROJECT_ID}/gcf-artifacts/your-another-function-name@sha256:example-hash-here"
)

for IMAGE_URL in "${FAILED_IMAGES[@]}"; do
  echo "📦 確認中: ${IMAGE_URL}"
  echo ""
  
  # Cloud Runで使用中かチェック
  echo "  Cloud Run サービスを確認中..."
  gcloud run services list --project=${PROJECT_ID} --region=${REGION} --format="table(metadata.name,spec.template.spec.containers[0].image)" | grep -i "$(echo $IMAGE_URL | cut -d'/' -f5 | cut -d'@' -f1)" || echo "  → Cloud Runでは使用されていません"
  
  # Cloud Functions (Gen2)で使用中かチェック
  echo "  Cloud Functions (Gen2) を確認中..."
  gcloud functions list --project=${PROJECT_ID} --region=${REGION} --gen2 --format="table(name,serviceConfig.container.image)" | grep -i "$(echo $IMAGE_URL | cut -d'/' -f5 | cut -d'@' -f1)" || echo "  → Cloud Functionsでは使用されていません"
  
  echo ""
  echo "  💡 詳細情報を取得:"
  echo "  gcloud artifacts docker images describe ${IMAGE_URL} --project=${PROJECT_ID}"
  echo ""
  echo "---"
  echo ""
done
