#!/usr/bin/env python3
"""
Artifact Registry の古いイメージを自動削除
Cloud Functions のデプロイ時に生成される古いイメージをクリーンアップ
"""

import subprocess
import json
import logging
import argparse
from datetime import datetime
from typing import List, Dict

# ログ設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class ArtifactRegistryCleaner:
    """Artifact Registry のクリーンアップ"""
    
    def __init__(self, project_id: str, region: str = 'asia-northeast1'):
        self.project_id = project_id
        self.region = region
        self.repository = 'gcf-artifacts'
    
    def list_images(self) -> List[Dict]:
        """リポジトリ内の全イメージを取得"""
        try:
            result = subprocess.run(
                ['gcloud', 'artifacts', 'docker', 'images', 'list',
                 f'{self.region}-docker.pkg.dev/{self.project_id}/{self.repository}',
                 '--project', self.project_id,
                 '--format', 'json'],
                capture_output=True,
                text=True,
                check=True
            )
            
            images = json.loads(result.stdout)
            logger.info(f"📋 {len(images)}個のイメージを検出")
            return images
            
        except subprocess.CalledProcessError as e:
            logger.error(f"イメージ一覧の取得に失敗: {e}")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析に失敗: {e}")
            return []
    
    def group_by_package(self, images: List[Dict]) -> Dict[str, List[Dict]]:
        """イメージをパッケージ（関数名）ごとにグループ化"""
        grouped = {}
        
        for img in images:
            package = img.get('package', '')
            if package not in grouped:
                grouped[package] = []
            grouped[package].append(img)
        
        return grouped
    
    def sort_by_update_time(self, images: List[Dict]) -> List[Dict]:
        """更新時刻でソート（最新順）"""
        def get_update_time(img):
            update_time = img.get('updateTime', '')
            if update_time:
                return datetime.fromisoformat(update_time.replace('Z', '+00:00'))
            return datetime.min
        
        return sorted(images, key=get_update_time, reverse=True)
    
    def detect_old_images(self, keep_count: int = 1) -> Dict[str, List[Dict]]:
        """古いイメージを検出"""
        images = self.list_images()
        grouped = self.group_by_package(images)
        old_images = {}
        
        logger.info(f"\n🔍 古いイメージを検出中（各関数ごとに最新{keep_count}個を保持）...")
        
        for package, package_images in grouped.items():
            sorted_images = self.sort_by_update_time(package_images)
            
            if len(sorted_images) > keep_count:
                old_images[package] = sorted_images[keep_count:]
                logger.info(f"  {package}")
                logger.info(f"    総数: {len(sorted_images)}個")
                logger.info(f"    保持: {keep_count}個")
                logger.info(f"    削除対象: {len(sorted_images) - keep_count}個")
        
        return old_images
    
    def check_image_in_use(self, image_url: str) -> bool:
        """イメージが使用中かどうかをチェック（Cloud Run/Cloud Functions）"""
        try:
            # 削除対象イメージのSHA256 digestを取得
            target_digest = None
            if '@sha256:' in image_url:
                target_digest = image_url.split('@sha256:')[1]
            
            # Cloud Runで使用中かチェック
            result = subprocess.run(
                ['gcloud', 'run', 'services', 'list',
                 '--project', self.project_id,
                 '--region', self.region,
                 '--format', 'json'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                services = json.loads(result.stdout)
                for service in services:
                    image = service.get('spec', {}).get('template', {}).get('spec', {}).get('containers', [{}])[0].get('image', '')
                    # タグ付きイメージの場合、digestを解決する必要があるが、簡易的にパッケージ名のみで判定
                    # ただし、:version_1 などのタグが付いている場合は、実際のdigestが異なる可能性が高い
                    # そのため、digestが完全一致する場合のみ「使用中」と判定
                    if target_digest and f'@sha256:{target_digest}' in image:
                        return True
                    # タグ付きイメージの場合、実際のdigestを取得する必要があるが、
                    # パフォーマンスを考慮して、同じパッケージ名でタグが付いている場合はスキップ（後で削除時にエラーで判断）
                    # ここではdigestが完全一致する場合のみ「使用中」と判定
                    if not target_digest and image_url.split('@')[0] in image and '@sha256:' not in image:
                        # タグ付きイメージの場合、実際のdigestが異なる可能性があるため、削除を試みる
                        # ここでは False を返して削除を試み、エラーで判断する
                        pass
            
            # Cloud Functions (Gen2)で使用中かチェック
            result = subprocess.run(
                ['gcloud', 'functions', 'list',
                 '--project', self.project_id,
                 '--regions', self.region,
                 '--gen2',
                 '--format', 'json'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                functions = json.loads(result.stdout)
                for func in functions:
                    service_config = func.get('serviceConfig', {})
                    image = service_config.get('container', {}).get('image', '')
                    if target_digest and f'@sha256:{target_digest}' in image:
                        return True
            
            return False
        except Exception as e:
            logger.debug(f"使用中チェックエラー: {e}")
            # チェックに失敗しても続行（削除時にエラーで判断）
            return False
    
    def delete_image_tags(self, image_url: str) -> bool:
        """イメージのタグを削除"""
        try:
            # パッケージ名を取得
            if '@sha256:' in image_url:
                package_name = image_url.split('@sha256:')[0]
            else:
                package_name = image_url.split('@')[0]
            
            # タグ一覧を取得
            result = subprocess.run(
                ['gcloud', 'artifacts', 'docker', 'tags', 'list',
                 package_name,
                 '--project', self.project_id,
                 '--format', 'json'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                tags = json.loads(result.stdout)
                # 削除対象のdigestに関連するタグを削除
                target_digest = image_url.split('@sha256:')[1] if '@sha256:' in image_url else None
                
                for tag in tags:
                    tag_digest = tag.get('version', '').split('@sha256:')[-1] if '@sha256:' in tag.get('version', '') else None
                    if target_digest and tag_digest == target_digest:
                        tag_name = tag.get('tag', '')
                        if tag_name:
                            tag_url = f"{package_name}:{tag_name}"
                            logger.debug(f"タグを削除中: {tag_url}")
                            delete_tag_result = subprocess.run(
                                ['gcloud', 'artifacts', 'docker', 'tags', 'delete', tag_url,
                                 '--quiet', '--project', self.project_id],
                                capture_output=True,
                                text=True,
                                timeout=10
                            )
                            if delete_tag_result.returncode == 0:
                                logger.debug(f"タグ削除成功: {tag_url}")
                            else:
                                logger.debug(f"タグ削除失敗: {tag_url} - {delete_tag_result.stderr}")
                return True
            return False
        except Exception as e:
            logger.debug(f"タグ削除エラー: {e}")
            return False
    
    def delete_image(self, image_url: str) -> bool:
        """イメージを削除"""
        try:
            # 簡易的な使用中チェック（digestが完全一致する場合のみ）
            if self.check_image_in_use(image_url):
                logger.info(f"  ⚠️  このイメージは使用中（digest一致）のためスキップします")
                return False
            
            result = subprocess.run(
                ['gcloud', 'artifacts', 'docker', 'images', 'delete', image_url,
                 '--quiet', '--project', self.project_id],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                return True
            else:
                # エラーメッセージを詳細に表示
                error_msg = result.stderr.strip() if result.stderr else result.stdout.strip()
                
                # タグ付きイメージの場合、重要なタグ（:version_1, :latest）が含まれているかチェック
                if 'tagged' in error_msg.lower() or 'cannot delete' in error_msg.lower():
                    # エラーメッセージからタグ名を抽出
                    protected_tags = ['version_1', 'latest']
                    has_protected_tag = any(protected_tag in error_msg for protected_tag in protected_tags)
                    
                    if has_protected_tag:
                        logger.warning(f"  ⚠️  このイメージには重要なタグ（:version_1 または :latest）が付いています")
                        logger.warning(f"  ⚠️  現在のデプロイで使用中の可能性があるため、削除をスキップします")
                        logger.warning(f"  💡 新しいデプロイを行い、古いイメージへの参照を削除してから再試行してください")
                        return False
                    else:
                        logger.info(f"  🔖 タグが付いているため、タグを削除してから再試行します...")
                        if self.delete_image_tags(image_url):
                            # タグ削除後に再試行
                            result = subprocess.run(
                                ['gcloud', 'artifacts', 'docker', 'images', 'delete', image_url,
                                 '--quiet', '--project', self.project_id],
                                capture_output=True,
                                text=True,
                                timeout=30
                            )
                            if result.returncode == 0:
                                logger.info(f"  ✅ タグ削除後に削除成功")
                                return True
                            else:
                                error_msg = result.stderr.strip() if result.stderr else result.stdout.strip()
                                logger.warning(f"削除エラー詳細: {error_msg}")
                        else:
                            logger.warning(f"削除エラー詳細: {error_msg}")
                
                # 一般的なエラーの原因を推測
                if 'in use' in error_msg.lower() or 'used by' in error_msg.lower() or 'cannot delete' in error_msg.lower():
                    logger.warning(f"  💡 このイメージは現在使用中（デプロイ済み）の可能性があります")
                    logger.warning(f"  💡 タグ付きイメージ（:version_1など）が使用中の場合、同じパッケージの古いdigestも削除できない場合があります")
                    logger.warning(f"  💡 新しいデプロイを行い、古いイメージへの参照を削除してから再試行してください")
                elif 'permission' in error_msg.lower() or 'denied' in error_msg.lower():
                    logger.warning(f"  💡 IAM権限が不足している可能性があります")
                    logger.warning(f"  💡 必要な権限: Artifact Registry Writer")
                elif 'not found' in error_msg.lower():
                    logger.warning(f"  💡 イメージが見つからないか、既に削除されています")
                
                return False
                
        except subprocess.TimeoutExpired:
            logger.warning(f"タイムアウト: {image_url}")
            return False
        except Exception as e:
            logger.warning(f"削除エラー: {image_url} - {e}")
            return False
    
    def cleanup(self, dry_run: bool = True, keep_count: int = 1) -> Dict:
        """古いイメージを削除"""
        old_images = self.detect_old_images(keep_count)
        
        if not old_images:
            logger.info("✅ 削除対象のイメージはありません")
            return {'deleted': 0, 'kept': 0, 'failed': 0}
        
        total_deleted = 0
        total_kept = 0
        total_failed = 0
        
        logger.info("\n" + "="*60)
        logger.info("🗑️  削除実行")
        logger.info("="*60)
        
        if dry_run:
            logger.info("\n⚠️  DRY RUN モード（実際には削除しません）\n")
        
        for package, images in old_images.items():
            logger.info(f"\n📦 {package}:")
            
            for img in images:
                # version を使用してdigestを取得
                version = img.get('version', '')
                package = img.get('package', '')
                image_url = f"{package}@{version}" if version else package
                update_time = img.get('updateTime', 'N/A')
                
                if dry_run:
                    logger.info(f"  [DRY RUN] 削除: {update_time}")
                else:
                    if self.delete_image(image_url):
                        total_deleted += 1
                        logger.info(f"  ✅ 削除成功: {update_time}")
                    else:
                        total_failed += 1
                        logger.warning(f"  ❌ 削除失敗: {update_time}")
        
        # 保持されたイメージを数える
        all_images = self.list_images()
        grouped = self.group_by_package(all_images)
        for images in grouped.values():
            total_kept += min(keep_count, len(images))
        
        logger.info("\n" + "="*60)
        logger.info("📊 クリーンアップ結果")
        logger.info("="*60)
        logger.info(f"保持: {total_kept}個")
        
        if not dry_run:
            logger.info(f"削除成功: {total_deleted}個")
            logger.info(f"削除失敗: {total_failed}個")
        
        return {
            'deleted': total_deleted,
            'kept': total_kept,
            'failed': total_failed
        }
    
    def report_status(self):
        """現在のリポジトリの状態をレポート"""
        images = self.list_images()
        grouped = self.group_by_package(images)
        
        logger.info("\n" + "="*60)
        logger.info("📊 Artifact Registry の現在の状態")
        logger.info("="*60)
        
        total_images = len(images)
        logger.info(f"\n総イメージ数: {total_images}個")
        logger.info(f"パッケージ（関数）数: {len(grouped)}個\n")
        
        for package, package_images in sorted(grouped.items()):
            latest = self.sort_by_update_time(package_images)[0]
            latest_time = latest.get('updateTime', 'N/A')
            
            logger.info(f"📦 {package}")
            logger.info(f"  イメージ数: {len(package_images)}個")
            logger.info(f"  最新: {latest_time}")
    
    def estimate_cost_savings(self, keep_count: int = 1) -> Dict:
        """コスト削減効果を推定"""
        old_images = self.detect_old_images(keep_count)
        
        total_old = sum(len(images) for images in old_images.values())
        
        # 1つのイメージの推定サイズ（Cloud Functions Gen2 の典型的なサイズ）
        estimated_size_per_image = 0.4  # GB
        
        current_cost = max(0, (total_old * estimated_size_per_image - 0.5)) * 0.10
        if current_cost < 0:
            current_cost = 0
        
        logger.info("\n" + "="*60)
        logger.info("💰 推定コスト削減効果")
        logger.info("="*60)
        logger.info(f"削除対象イメージ: {total_old}個")
        logger.info(f"推定削減ストレージ: {total_old * estimated_size_per_image:.1f} GB")
        logger.info(f"推定月額削減: ${current_cost:.2f} (約{current_cost * 150:.0f}円)")


def main():
    parser = argparse.ArgumentParser(description='Artifact Registry の古いイメージをクリーンアップ')
    parser.add_argument('--project-id', required=True, help='GCPプロジェクトID')
    parser.add_argument('--region', default='asia-northeast1', help='リージョン')
    parser.add_argument('--keep-count', type=int, default=1, help='各パッケージで保持するイメージ数（デフォルト: 1）')
    parser.add_argument('--confirm', action='store_true', help='実際に削除を実行')
    parser.add_argument('--report', action='store_true', help='現在の状態をレポート')
    parser.add_argument('--estimate', action='store_true', help='コスト削減効果を推定')
    
    args = parser.parse_args()
    
    cleaner = ArtifactRegistryCleaner(args.project_id, args.region)
    
    if args.report:
        cleaner.report_status()
    
    if args.estimate:
        cleaner.estimate_cost_savings(args.keep_count)
    
    if args.confirm or not (args.report or args.estimate):
        results = cleaner.cleanup(dry_run=not args.confirm, keep_count=args.keep_count)
        
        if not args.confirm:
            logger.info("\n💡 実際に削除するには:")
            logger.info(f"   python cleanup_artifacts.py --project-id {args.project_id} --confirm --keep-count {args.keep_count}")


if __name__ == "__main__":
    main()

