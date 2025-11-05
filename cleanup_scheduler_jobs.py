#!/usr/bin/env python3
"""
削除済みターゲットのCloud Schedulerジョブを検出して削除
"""

import os
import json
import logging
import subprocess
from typing import List, Dict, Optional
import argparse

# ログ設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class SchedulerJobCleaner:
    """Cloud Schedulerジョブのクリーンアップ"""
    
    def __init__(self, project_id: str, region: str = 'asia-northeast1'):
        self.project_id = project_id
        self.region = region
    
    def get_all_scheduler_jobs(self) -> List[Dict]:
        """全てのCloud Schedulerジョブを取得"""
        try:
            result = subprocess.run(
                ['gcloud', 'scheduler', 'jobs', 'list', 
                 '--project', self.project_id,
                 '--location', self.region,
                 '--format', 'json'],
                capture_output=True,
                text=True,
                check=True
            )
            
            jobs = json.loads(result.stdout)
            logger.info(f"📋 {len(jobs)}個のスケジューラージョブを検出")
            return jobs
            
        except subprocess.CalledProcessError as e:
            logger.error(f"スケジューラージョブ一覧の取得に失敗: {e}")
            return []
    
    def get_job_target_url(self, job_name: str) -> Optional[str]:
        """ジョブのターゲットURLを取得"""
        try:
            result = subprocess.run(
                ['gcloud', 'scheduler', 'jobs', 'describe', job_name,
                 '--project', self.project_id,
                 '--location', self.region,
                 '--format', 'value(httpTarget.uri)'],
                capture_output=True,
                text=True
            )
            
            url = result.stdout.strip()
            return url if url else None
            
        except Exception as e:
            logger.debug(f"{job_name}のURL取得エラー: {e}")
            return None
    
    def check_target_exists(self, job_name: str) -> tuple[bool, Optional[str]]:
        """ターゲットが存在するか確認"""
        try:
            # ジョブの詳細を取得
            result = subprocess.run(
                ['gcloud', 'scheduler', 'jobs', 'describe', job_name,
                 '--project', self.project_id,
                 '--location', self.region,
                 '--format', 'json'],
                capture_output=True,
                text=True,
                check=True
            )
            
            job_data = json.loads(result.stdout)
            
            # HTTPターゲットのURLを取得
            url = job_data.get('httpTarget', {}).get('uri', '')
            if not url:
                logger.debug(f"{job_name}: URLが設定されていない")
                return False, None
            
            # URLからサービス名を抽出
            # 例: https://service-name-xxx-an.a.run.app/ -> service-name
            service_name = None
            
            if 'cloudfunctions.net' in url or '.run.app' in url:
                # Cloud Functions / Cloud Run
                # URLの構造からサービス名を抽出
                if 'cloudfunctions.net' in url:
                    # Cloud Functions: https://REGION-PROJECT.cloudfunctions.net/FUNCTION_NAME
                    parts = url.split('/functions/')
                    if len(parts) > 1:
                        service_name = parts[1].split('?')[0].split('/')[0]
                elif '.run.app' in url:
                    # Cloud Run: https://SERVICE-NAME-xxxxx-an.a.run.app
                    # 最初のハイフンまでの部分を取得
                    domain = url.split('//')[1].split('.run.app')[0]
                    parts = domain.split('-')
                    # 長いrandom suffixを除く（最後の-xxxの部分を除く）
                    if len(parts) >= 3:
                        # 最後のハイフンより前の部分を結合
                        service_name = '-'.join(parts[:-2]) if len(parts) > 3 else parts[0]
                    else:
                        service_name = parts[0]
            
            if not service_name:
                logger.warning(f"{job_name}: サービス名を抽出できませんでした")
                return False, None
            
            # Cloud Run として存在確認
            result = subprocess.run(
                ['gcloud', 'run', 'services', 'describe', service_name,
                 '--region', self.region,
                 '--project', self.project_id],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                logger.debug(f"{job_name}: Cloud Runサービス '{service_name}' が存在")
                return True, service_name
            
            # Cloud Functions として存在確認
            result = subprocess.run(
                ['gcloud', 'functions', 'describe', service_name,
                 '--region', self.region,
                 '--project', self.project_id],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                logger.debug(f"{job_name}: Cloud Functions '{service_name}' が存在")
                return True, service_name
            
            logger.warning(f"{job_name}: ターゲットサービス '{service_name}' が存在しません")
            return False, service_name
            
        except Exception as e:
            logger.error(f"{job_name}のターゲット確認中にエラー: {e}")
            return False, None
    
    def detect_dead_jobs(self, dry_run: bool = True) -> List[Dict]:
        """削除済みターゲットのジョブを検出"""
        jobs = self.get_all_scheduler_jobs()
        dead_jobs = []
        
        logger.info("\n🔍 スケジューラージョブのターゲットを確認中...")
        
        for job in jobs:
            job_name = job['name'].split('/')[-1]
            state = job.get('state', 'UNKNOWN')
            
            if state != 'ENABLED':
                logger.debug(f"⏸️  {job_name}: {state}のためスキップ")
                continue
            
            # ターゲットの存在確認
            exists, service_name = self.check_target_exists(job_name)
            
            if not exists:
                schedule = job.get('schedule', 'N/A')
                url = job.get('httpTarget', {}).get('uri', 'N/A')
                
                dead_job = {
                    'name': job_name,
                    'schedule': schedule,
                    'url': url,
                    'service_name': service_name,
                    'state': state
                }
                
                dead_jobs.append(dead_job)
                logger.warning(f"❌ {job_name}: ターゲットが存在しない")
                logger.info(f"   URL: {url}")
                logger.info(f"   スケジュール: {schedule}")
            else:
                logger.info(f"✅ {job_name}: 正常")
        
        return dead_jobs
    
    def report_dead_jobs(self, dead_jobs: List[Dict], dry_run: bool = True):
        """削除対象ジョブのレポートを出力"""
        logger.info("\n" + "="*60)
        logger.info("📊 削除対象Cloud Schedulerジョブ")
        logger.info("="*60)
        
        if not dead_jobs:
            logger.info("✅ 削除対象のジョブはありません")
            return
        
        logger.info(f"\n⚠️ {len(dead_jobs)}個の削除対象ジョブを検出:")
        logger.info("-"*60)
        
        for job in dead_jobs:
            logger.info(f"ジョブ名: {job['name']}")
            logger.info(f"  ターゲットURL: {job['url']}")
            logger.info(f"  推定サービス名: {job.get('service_name', 'N/A')}")
            logger.info(f"  スケジュール: {job['schedule']}")
            logger.info("")
        
        if not dry_run:
            logger.warning("\n🚨 実際に削除するには --confirm フラグを付けて実行してください")
        else:
            logger.info("\n💡 これらを実際に削除するには:")
            logger.info("   python cleanup_scheduler_jobs.py --project-id PROJECT_ID --confirm")
    
    def delete_job(self, job_name: str) -> bool:
        """ジョブを削除"""
        try:
            subprocess.run(
                ['gcloud', 'scheduler', 'jobs', 'delete', job_name,
                 '--project', self.project_id,
                 '--location', self.region,
                 '--quiet'],
                capture_output=True,
                text=True,
                check=True
            )
            logger.info(f"✅ 削除成功: {job_name}")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ 削除失敗: {job_name} - {e}")
            return False
    
    def delete_dead_jobs(self, dead_jobs: List[Dict], confirm: bool = False) -> Dict:
        """削除対象ジョブを削除"""
        if not confirm:
            logger.warning("⚠️ 削除確認フラグが設定されていません")
            return {'deleted': 0, 'failed': 0}
        
        results = {'deleted': 0, 'failed': 0, 'deleted_jobs': []}
        
        for job in dead_jobs:
            job_name = job['name']
            
            if self.delete_job(job_name):
                results['deleted'] += 1
                results['deleted_jobs'].append(job_name)
            else:
                results['failed'] += 1
        
        return results


def main():
    parser = argparse.ArgumentParser(description='削除済みターゲットのCloud Schedulerジョブを検出・削除')
    parser.add_argument('--project-id', required=True, help='GCPプロジェクトID')
    parser.add_argument('--region', default='asia-northeast1', help='リージョン')
    parser.add_argument('--confirm', action='store_true', help='実際に削除を実行')
    
    args = parser.parse_args()
    
    cleaner = SchedulerJobCleaner(args.project_id, args.region)
    dead_jobs = cleaner.detect_dead_jobs(dry_run=not args.confirm)
    
    cleaner.report_dead_jobs(dead_jobs, dry_run=not args.confirm)
    
    if args.confirm and dead_jobs:
        logger.info("\n🗑️  削除を実行中...")
        results = cleaner.delete_dead_jobs(dead_jobs, confirm=True)
        
        logger.info("\n" + "="*60)
        logger.info("📊 削除結果")
        logger.info("="*60)
        logger.info(f"削除成功: {results['deleted']}個")
        logger.info(f"削除失敗: {results['failed']}個")
        
        if results['deleted_jobs']:
            logger.info("\n削除されたジョブ:")
            for job_name in results['deleted_jobs']:
                logger.info(f"  - {job_name}")


if __name__ == "__main__":
    main()

