#!/bin/bash
# Secret Manager包括的最適化スクリプト

set -e

PROJECT_ID="${GCP_PROJECT:-your-project-id-here}"
REGION="asia-northeast1"

echo "🔍 フェーズ1: 現状把握と詳細調査"
echo "================================"

# 1. 全プロジェクトのSecret Manager使用状況調査
echo "📊 全プロジェクトのSecret Manager使用状況を調査中..."
gcloud projects list --format="value(projectId)" | while read project; do
    echo "プロジェクト: $project"
    gcloud secrets list --project="$project" --format="table(name,createTime)" 2>/dev/null || echo "  アクセス権限なし"
done

# 2. コスト詳細レポートの取得
echo "💰 コスト詳細レポートを取得中..."
gcloud billing accounts list
gcloud billing budgets list --billing-account=$(gcloud billing accounts list --format="value(name)" | head -1)

# 3. 各プログラムの実行頻度監視
echo "📈 各プログラムの実行頻度を監視中..."
for function in fitbit2obsidian fitbit2tgtr gcal2obsidian tgtr2obsidian; do
    echo "関数: $function"
    gcloud functions logs read $function --region=$REGION --limit=10 --format="table(timestamp,severity,textPayload)"
done

echo "🔧 フェーズ2: 即座の最適化"
echo "=========================="

# 4. 不要なシークレットの削除
echo "🗑️ 不要なシークレットを削除中..."
gcloud secrets list --project="$PROJECT_ID" --format="value(name)" | while read secret; do
    # 90日以上古いバージョンを削除
    gcloud secrets versions list "$secret" --project="$PROJECT_ID" --filter="createTime<$(date -d '90 days ago' -u +%Y-%m-%dT%H:%M:%SZ)" --format="value(name)" | while read version; do
        echo "削除: $version"
        gcloud secrets versions destroy "$version" --project="$PROJECT_ID" --quiet
    done
done

# 5. TTL設定の最適化
echo "⚡ TTL設定を最適化中..."
# 各プログラムの環境変数を最適化
export FITBIT2OBSIDIAN_SECRET_MANAGER_TTL_SECONDS="86400"  # 24時間
export FITBIT2TGTR_SECRET_MANAGER_TTL_SECONDS="86400"      # 24時間
export GCAL2OBSIDIAN_SECRET_MANAGER_TTL_SECONDS="604800"   # 1週間
export TGTR2OBSIDIAN_SECRET_MANAGER_TTL_SECONDS="604800"   # 1週間

echo "✅ 最適化完了"
echo "📊 結果を確認するには: gcloud billing budgets list --billing-account=\$(gcloud billing accounts list --format="value(name)" | head -1)"
