#!/bin/bash
# Secret Manager最適化スクリプト
# 生成日時: 2025-11-03T18:30:14.916517

echo "🔧 Secret Manager最適化を開始..."

# 環境変数を設定
export FITBIT2OBSIDIAN_SECRET_MANAGER_TTL_SECONDS="86400"
export FITBIT2OBSIDIAN_SECRET_KEEP_LAST="1"
export FITBIT2OBSIDIAN_SECRET_CLEANUP_MODE="latest"
export FITBIT2TGTR_SECRET_MANAGER_TTL_SECONDS="86400"
export FITBIT2TGTR_SECRET_KEEP_LAST="1"
export FITBIT2TGTR_SECRET_CLEANUP_MODE="latest"

# 各プログラムのデプロイ時に最適化設定を適用
echo "📋 最適化された環境変数:"
env | grep -E "(SECRET_MANAGER_TTL_SECONDS|SECRET_KEEP_LAST|SECRET_CLEANUP_MODE)" | sort

echo "✅ 環境変数設定完了"
echo "💡 各プログラムのデプロイ時にこれらの環境変数が適用されます"
