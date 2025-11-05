#!/bin/bash
PROJECT_ID="${GCP_PROJECT:-your-project-id-here}"
REGION="asia-northeast1"
REPO="gcf-artifacts"

echo "🔍 削除失敗したイメージの詳細を確認中..."
echo ""

# イメージ一覧の取得例
# 実際の関数名に置き換えて使用してください
echo "📦 関数名のイメージ:"
echo "gcloud artifacts docker images list \\"
echo "  asia-northeast1-docker.pkg.dev/\${PROJECT_ID}/\${REPO}/your-function-name \\"
echo "  --project=\${PROJECT_ID} \\"
echo "  --format=\"table(package,version,updateTime,createTime)\" \\"
echo "  --sort-by=~updateTime"

echo ""
echo "📦 別の関数のイメージ:"
echo "gcloud artifacts docker images list \\"
echo "  asia-northeast1-docker.pkg.dev/\${PROJECT_ID}/\${REPO}/your-another-function-name \\"
echo "  --project=\${PROJECT_ID} \\"
echo "  --format=\"table(package,version,updateTime,createTime)\" \\"
echo "  --sort-by=~updateTime"

echo ""
echo "💡 失敗したイメージの詳細を確認するには:"
echo "gcloud artifacts docker images describe <PACKAGE>@<VERSION> --project=${PROJECT_ID}"
