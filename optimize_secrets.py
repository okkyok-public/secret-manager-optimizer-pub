#!/usr/bin/env python3
"""
Secret Manager最適化システム
全プログラムのシークレット管理を統一して最適化する
"""

import os
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from google.cloud import secretmanager
from dataclasses import dataclass
import argparse

# ログ設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class SecretConfig:
    """シークレット設定"""
    name: str
    project_id: str
    keep_versions: int = 1
    ttl_hours: int = 24
    cleanup_enabled: bool = True
    programs: List[str] = None

class SecretManagerOptimizer:
    """Secret Manager最適化クラス"""
    
    def __init__(self, project_id: str):
        self.project_id = project_id
        self.client = secretmanager.SecretManagerServiceClient()
        self.configs = self._load_configs()
    
    def _load_configs(self) -> Dict[str, SecretConfig]:
        """設定を読み込み"""
        return {
            'fitbit-refresh-token': SecretConfig(
                name='fitbit-refresh-token',
                project_id=self.project_id,
                keep_versions=1,  # 最新1個のみ保持
                ttl_hours=24,     # 24時間キャッシュ
                cleanup_enabled=True,
                programs=['fitbit2obsidian', 'fitbit2tgtr']
            ),
        }
    
    def cleanup_all_secrets(self) -> Dict[str, int]:
        """全シークレットのクリーンアップを実行"""
        results = {}
        
        for secret_name, config in self.configs.items():
            if config.cleanup_enabled:
                try:
                    destroyed = self._cleanup_secret_versions(
                        secret_name, 
                        config.keep_versions
                    )
                    results[secret_name] = destroyed
                    logger.info(f"✅ {secret_name}: {destroyed}個のバージョンを削除")
                except Exception as e:
                    logger.error(f"❌ {secret_name}のクリーンアップに失敗: {e}")
                    results[secret_name] = 0
        
        return results
    
    def _cleanup_secret_versions(self, secret_name: str, keep_last: int) -> int:
        """シークレットバージョンのクリーンアップ"""
        parent = f"projects/{self.project_id}/secrets/{secret_name}"
        
        try:
            versions = list(self.client.list_secret_versions(request={"parent": parent}))
        except Exception as e:
            logger.warning(f"シークレット {secret_name} が見つかりません: {e}")
            return 0
        
        # 作成日時で新しい順にソート
        versions_sorted = sorted(
            versions,
            key=lambda v: v.create_time.timestamp() if v.create_time else 0,
            reverse=True,
        )
        
        destroyed = 0
        for idx, version in enumerate(versions_sorted):
            # 最新のkeep_last個は保持
            if idx < keep_last:
                continue
            
            # 既にDESTROYEDはスキップ
            if version.state == secretmanager.SecretVersion.State.DESTROYED:
                continue
            
            try:
                self.client.destroy_secret_version(request={"name": version.name})
                destroyed += 1
                logger.debug(f"削除: {version.name}")
            except Exception as e:
                logger.warning(f"バージョン削除に失敗: {version.name} - {e}")
        
        return destroyed
    
    def generate_optimized_env_vars(self) -> Dict[str, str]:
        """最適化された環境変数を生成"""
        env_vars = {}
        
        for secret_name, config in self.configs.items():
            # 各プログラム用の環境変数を生成
            for program in config.programs:
                prefix = program.upper().replace('-', '_')
                
                # TTL設定
                env_vars[f"{prefix}_SECRET_MANAGER_TTL_SECONDS"] = str(config.ttl_hours * 3600)
                
                # バージョン保持設定
                env_vars[f"{prefix}_SECRET_KEEP_LAST"] = str(config.keep_versions)
                
                # クリーンアップ設定
                env_vars[f"{prefix}_SECRET_CLEANUP_MODE"] = "latest" if config.cleanup_enabled else "disabled"
        
        return env_vars
    
    def create_optimization_script(self, output_file: str = "optimize_secrets.sh"):
        """最適化スクリプトを生成"""
        env_vars = self.generate_optimized_env_vars()
        
        script_content = f"""#!/bin/bash
# Secret Manager最適化スクリプト
# 生成日時: {datetime.now().isoformat()}

echo "🔧 Secret Manager最適化を開始..."

# 環境変数を設定
"""
        
        for key, value in env_vars.items():
            script_content += f'export {key}="{value}"\n'
        
        script_content += """
# 各プログラムのデプロイ時に最適化設定を適用
echo "📋 最適化された環境変数:"
env | grep -E "(SECRET_MANAGER_TTL_SECONDS|SECRET_KEEP_LAST|SECRET_CLEANUP_MODE)" | sort

echo "✅ 環境変数設定完了"
echo "💡 各プログラムのデプロイ時にこれらの環境変数が適用されます"
"""
        
        with open(output_file, 'w') as f:
            f.write(script_content)
        
        os.chmod(output_file, 0o755)
        logger.info(f"最適化スクリプトを生成しました: {output_file}")
    
    def estimate_cost_savings(self) -> Dict[str, float]:
        """コスト削減効果を推定"""
        savings = {}
        
        for secret_name, config in self.configs.items():
            # 現在の推定コスト（月額）
            current_versions = 10  # 推定
            current_accesses = 200  # 推定
            
            # 最適化後の推定コスト
            optimized_versions = config.keep_versions
            optimized_accesses = current_accesses // (config.ttl_hours // 6)  # TTL延長による削減
            
            # コスト計算（USD）
            version_cost_saving = (current_versions - optimized_versions) * 0.06
            access_cost_saving = (current_accesses - optimized_accesses) * 0.03 / 10000
            
            total_saving = version_cost_saving + access_cost_saving
            savings[secret_name] = total_saving
        
        return savings

def main():
    parser = argparse.ArgumentParser(description='Secret Manager最適化システム')
    parser.add_argument('--project-id', required=True, help='GCPプロジェクトID')
    parser.add_argument('--cleanup', action='store_true', help='クリーンアップを実行')
    parser.add_argument('--generate-script', action='store_true', help='最適化スクリプトを生成')
    parser.add_argument('--estimate', action='store_true', help='コスト削減効果を推定')
    
    args = parser.parse_args()
    
    optimizer = SecretManagerOptimizer(args.project_id)
    
    if args.cleanup:
        logger.info("🧹 シークレットクリーンアップを実行中...")
        results = optimizer.cleanup_all_secrets()
        
        total_destroyed = sum(results.values())
        logger.info(f"📊 クリーンアップ結果: 合計 {total_destroyed} 個のバージョンを削除")
        
        for secret_name, count in results.items():
            logger.info(f"  - {secret_name}: {count} 個")
    
    if args.generate_script:
        logger.info("📝 最適化スクリプトを生成中...")
        optimizer.create_optimization_script()
    
    if args.estimate:
        logger.info("💰 コスト削減効果を推定中...")
        savings = optimizer.estimate_cost_savings()
        
        total_saving = sum(savings.values())
        logger.info(f"📈 推定月額コスト削減: ${total_saving:.2f}")
        
        for secret_name, saving in savings.items():
            logger.info(f"  - {secret_name}: ${saving:.2f}")

if __name__ == "__main__":
    main()
