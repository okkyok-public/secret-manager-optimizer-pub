#!/usr/bin/env python3
"""
Secret Managerコスト監視システム
"""

import os
import json
import logging
from datetime import datetime, timedelta
from google.cloud import secretmanager
from google.cloud import billing

def monitor_secret_manager_costs():
    """Secret Managerのコストを監視"""
    print("🔍 Secret Managerコスト監視を開始...")
    
    # プロジェクトIDを取得
    project_id = os.environ.get('GCP_PROJECT', 'your-project-id-here')
    
    # Secret Managerクライアント
    secret_client = secretmanager.SecretManagerServiceClient()
    
    # 全シークレットの情報を取得
    parent = f"projects/{project_id}"
    secrets = list(secret_client.list_secrets(request={"parent": parent}))
    
    total_secrets = len(secrets)
    total_versions = 0
    
    print(f"📊 プロジェクト: {project_id}")
    print(f"   シークレット数: {total_secrets}")
    
    for secret in secrets:
        secret_name = secret.name.split('/')[-1]
        versions = list(secret_client.list_secret_versions(request={"parent": secret.name}))
        total_versions += len(versions)
        
        print(f"   - {secret_name}: {len(versions)}個のバージョン")
    
    print(f"   総バージョン数: {total_versions}")
    
    # コスト計算
    secret_cost = total_secrets * 0.06  # $0.06 per secret per month
    version_cost = total_versions * 0.06  # $0.06 per version per month
    total_cost = secret_cost + version_cost
    
    print(f"💰 推定月額コスト:")
    print(f"   シークレット保存: ${secret_cost:.2f}")
    print(f"   バージョン保存: ${version_cost:.2f}")
    print(f"   合計: ${total_cost:.2f}")
    
    # アラート条件
    if total_cost > 5.0:  # 月額$5以上の場合
        print("⚠️  警告: コストが月額$5を超えています")
    
    if total_versions > 50:  # バージョン数が50以上の場合
        print("⚠️  警告: バージョン数が50を超えています")
    
    return {
        'total_secrets': total_secrets,
        'total_versions': total_versions,
        'estimated_cost': total_cost
    }

if __name__ == "__main__":
    monitor_secret_manager_costs()
