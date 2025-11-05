#!/usr/bin/env python3
"""
未使用シークレット検出システム
Secret Managerで使われていないシークレットを自動検出
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from google.cloud import secretmanager
from google.cloud import logging_v2
import argparse

# ログ設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class UnusedSecretsDetector:
    """未使用シークレット検出クラス"""
    
    def __init__(self, project_id: str, unused_days: int = 90):
        self.project_id = project_id
        self.unused_days = unused_days
        self.client = secretmanager.SecretManagerServiceClient()
        self.logging_client = logging_v2.Client(project=project_id)
        
        # 管理対象のシークレットリスト（使用中と確定しているもの）
        self.known_secrets = {
            'fitbit-refresh-token',
            'WEBDAV_BASE_URL',
            'WEBDAV_USERNAME',
            'WEBDAV_PASSWORD',
            'WEBDAV_BASE_URL_2',
            'WEBDAV_USERNAME_2',
            'WEBDAV_PASSWORD_2',
            'EVERNOTE_ACCESS_TOKEN',
            'EVERNOTE_CONSUMER_KEY',
            'EVERNOTE_CONSUMER_SECRET',
            'gcal-obsidian-key'
        }
    
    def list_all_secrets(self) -> List[str]:
        """プロジェクト内の全てのシークレットを一覧"""
        parent = f"projects/{self.project_id}"
        
        try:
            secrets = list(self.client.list_secrets(request={"parent": parent}))
            return [secret.name.split('/')[-1] for secret in secrets]
        except Exception as e:
            logger.error(f"シークレット一覧の取得に失敗: {e}")
            return []
    
    def get_last_access_time(self, secret_name: str) -> Optional[datetime]:
        """Audit Logsから最後のアクセス日時を取得"""
        secret_resource = f"projects/{self.project_id}/secrets/{secret_name}"
        
        # 監査ログで最後のアクセスを検索
        try:
            # Cloud Logging でSecret Managerのアクセスログを検索
            filter_str = f"""
resource.type="secretmanager.googleapis.com/Secret"
resource.labels.secret_id="{secret_name}"
severity=INFO
protoPayload.methodName=("google.cloud.secretmanager.v1.SecretManagerService.AccessSecretVersion")
"""
            
            entries = self.logging_client.list_entries(
                filter_=filter_str,
                order_by='timestamp desc',
                page_size=1
            )
            
            for entry in entries:
                return entry.timestamp
            
            return None
            
        except Exception as e:
            logger.debug(f"{secret_name}のアクセスログ取得エラー: {e}")
            return None
    
    def get_secret_create_time(self, secret_name: str) -> Optional[datetime]:
        """シークレットの作成日時を取得"""
        name = f"projects/{self.project_id}/secrets/{secret_name}"
        
        try:
            secret = self.client.get_secret(request={"name": name})
            return secret.create_time
        except Exception as e:
            logger.debug(f"{secret_name}の作成日時取得エラー: {e}")
            return None
    
    def check_iam_bindings(self, secret_name: str) -> List[str]:
        """IAMポリシーからアクセス権限を持つエンティティを取得"""
        name = f"projects/{self.project_id}/secrets/{secret_name}"
        bindings = []
        
        try:
            policy = self.client.get_iam_policy(request={"resource": name})
            
            for binding in policy.bindings:
                bindings.extend(binding.members)
            
            return bindings
            
        except Exception as e:
            logger.debug(f"{secret_name}のIAMポリシー取得エラー: {e}")
            return []
    
    def detect_unused_secrets(self, dry_run: bool = True) -> Dict[str, Dict]:
        """未使用シークレットを検出"""
        all_secrets = self.list_all_secrets()
        unused_secrets = {}
        
        cutoff_date = datetime.now() - timedelta(days=self.unused_days)
        
        logger.info(f"📋 シークレット検証を開始（{len(all_secrets)}個）")
        logger.info(f"🕐 {self.unused_days}日以上アクセスがないシークレットを検出")
        
        for secret_name in all_secrets:
            # 管理対象リストに含まれている場合はスキップ
            if secret_name in self.known_secrets:
                logger.debug(f"✅ {secret_name}: 管理対象シークレット")
                continue
            
            logger.info(f"🔍 検証中: {secret_name}")
            
            # 最後のアクセス日時を取得
            last_access = self.get_last_access_time(secret_name)
            
            # アクセスログがない場合、作成日時を使用
            if last_access is None:
                create_time = self.get_secret_create_time(secret_name)
                if create_time:
                    last_access = create_time
                else:
                    logger.warning(f"⚠️ {secret_name}: 日時情報が取得できません")
                    continue
            
            # IAMポリシーを確認
            iam_bindings = self.check_iam_bindings(secret_name)
            
            # 未使用の判定
            days_unused = (datetime.now(last_access.tzinfo) - last_access).days if last_access.tzinfo else (datetime.now() - last_access.replace(tzinfo=None)).days
            
            unused_secrets[secret_name] = {
                'last_access': last_access.isoformat() if last_access else None,
                'days_unused': days_unused,
                'iam_bindings': len(iam_bindings),
                'status': 'potential_unused' if days_unused >= self.unused_days else 'recently_accessed'
            }
            
            if days_unused >= self.unused_days:
                logger.warning(f"🚨 {secret_name}: {days_unused}日未使用（最後のアクセス: {last_access}）")
        
        return unused_secrets
    
    def report_unused_secrets(self, unused_secrets: Dict[str, Dict], dry_run: bool = True):
        """未使用シークレットのレポートを出力"""
        logger.info("\n" + "="*60)
        logger.info("📊 未使用シークレット検出レポート")
        logger.info("="*60)
        
        potentially_unused = {k: v for k, v in unused_secrets.items() if v['status'] == 'potential_unused'}
        
        if not potentially_unused:
            logger.info("✅ 未使用と思われるシークレットは見つかりませんでした")
            return
        
        logger.info(f"\n⚠️ {len(potentially_unused)}個の未使用シークレット候補:")
        logger.info("-"*60)
        
        for secret_name, info in potentially_unused.items():
            logger.info(f"名前: {secret_name}")
            logger.info(f"  最後のアクセス: {info['last_access']}")
            logger.info(f"  未使用期間: {info['days_unused']}日")
            logger.info(f"  IAMバインディング数: {info['iam_bindings']}")
            logger.info("")
        
        if not dry_run:
            logger.warning("\n🚨 実際に削除するには --confirm フラグを付けて実行してください")
        else:
            logger.info("\n💡 これらを実際に削除するには:")
            logger.info("   python detect_unused_secrets.py --project-id PROJ --confirm")
    

def main():
    parser = argparse.ArgumentParser(description='Secret Manager未使用シークレット検出')
    parser.add_argument('--project-id', required=True, help='GCPプロジェクトID')
    parser.add_argument('--unused-days', type=int, default=90, help='未使用とみなす日数（デフォルト: 90日）')
    parser.add_argument('--confirm', action='store_true', help='実際に削除を実行')
    
    args = parser.parse_args()
    
    detector = UnusedSecretsDetector(args.project_id, args.unused_days)
    unused_secrets = detector.detect_unused_secrets(dry_run=not args.confirm)
    
    detector.report_unused_secrets(unused_secrets, dry_run=not args.confirm)
    
    if args.confirm:
        logger.info("\n⚠️ シークレットの削除は危険なため、自動削除は実装していません")
        logger.info("🔒 手動で確認して削除してください")


if __name__ == "__main__":
    main()

