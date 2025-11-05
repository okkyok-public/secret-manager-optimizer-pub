#!/usr/bin/env python3
"""
Cloud Functions用のエントリーポイント
Secret Manager最適化の自動実行
"""

import os
import json
import logging
import subprocess
from optimize_secrets import SecretManagerOptimizer

# ログ設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def optimize_secrets_handler(request):
    """Cloud Functions用のエントリーポイント"""
    try:
        # リクエストの解析
        if request.method != 'POST':
            return {'error': 'Method not allowed'}, 405
        
        payload = request.get_json() or {}
        action = payload.get('action', 'cleanup_and_optimize')
        
        # プロジェクトIDを取得
        project_id = os.environ.get('GCP_PROJECT', 'your-project-id-here')
        
        logger.info(f"Secret Manager最適化を開始: {action}")
        
        # 最適化システムを初期化
        optimizer = SecretManagerOptimizer(project_id)
        
        results = {}
        
        if action in ['cleanup_and_optimize', 'cleanup']:
            # クリーンアップを実行
            cleanup_results = optimizer.cleanup_all_secrets()
            results['cleanup'] = cleanup_results
            
            total_destroyed = sum(cleanup_results.values())
            logger.info(f"クリーンアップ完了: {total_destroyed}個のバージョンを削除")
        
        if action in ['cleanup_and_optimize', 'estimate']:
            # コスト削減効果を推定
            savings = optimizer.estimate_cost_savings()
            results['cost_savings'] = savings
            
            total_saving = sum(savings.values())
            logger.info(f"推定月額コスト削減: ${total_saving:.2f}")
        
        if action == 'generate_config':
            # 最適化設定を生成
            env_vars = optimizer.generate_optimized_env_vars()
            results['optimized_env_vars'] = env_vars
        
        if action == 'cleanup_scheduler_jobs':
            # 削除済みターゲットのSchedulerジョブを検出
            dead_jobs = _detect_dead_scheduler_jobs(project_id)
            results['dead_jobs'] = dead_jobs
            logger.info(f"削除対象ジョブ: {len(dead_jobs)}個")
        
        return {
            'status': 'success',
            'action': action,
            'results': results,
            'message': f'Secret Manager最適化が完了しました: {action}'
        }, 200
        
    except Exception as e:
        logger.error(f"最適化処理でエラーが発生: {e}")
        return {
            'status': 'error',
            'error': str(e),
            'message': '最適化処理中にエラーが発生しました'
        }, 500

def _detect_dead_scheduler_jobs(project_id: str, region: str = 'asia-northeast1') -> list:
    """削除済みターゲットのCloud Schedulerジョブを検出"""
    try:
        # 全てのスケジューラージョブを取得
        result = subprocess.run(
            ['gcloud', 'scheduler', 'jobs', 'list',
             '--project', project_id,
             '--location', region,
             '--format', 'json'],
            capture_output=True,
            text=True,
            check=True
        )
        
        jobs = json.loads(result.stdout)
        dead_jobs = []
        
        for job in jobs:
            job_name = job['name'].split('/')[-1]
            
            # ターゲットURLを取得
            url = job.get('httpTarget', {}).get('uri', '')
            if not url:
                continue
            
            # サービス名を抽出（Cloud Runの場合）
            if '.run.app' in url:
                domain = url.split('//')[1].split('.run.app')[0]
                parts = domain.split('-')
                if len(parts) >= 3:
                    service_name = '-'.join(parts[:-2])
                else:
                    service_name = parts[0]
                
                # サービスが存在するか確認
                result = subprocess.run(
                    ['gcloud', 'run', 'services', 'describe', service_name,
                     '--region', region,
                     '--project', project_id],
                    capture_output=True,
                    text=True
                )
                
                if result.returncode != 0:
                    dead_jobs.append({
                        'name': job_name,
                        'url': url,
                        'type': 'cloud-run'
                    })
        
        return dead_jobs
        
    except Exception as e:
        logger.error(f"スケジューラージョブの検出エラー: {e}")
        return []

# ローカルテスト用
if __name__ == "__main__":
    import os
    from unittest.mock import Mock
    
    # モックリクエストを作成
    mock_request = Mock()
    mock_request.method = 'POST'
    mock_request.get_json.return_value = {'action': 'cleanup_and_optimize'}
    
    # 環境変数を設定（テスト用）
    os.environ['GCP_PROJECT'] = os.environ.get('GCP_PROJECT', 'your-project-id-here')
    
    # テスト実行
    result, status_code = optimize_secrets_handler(mock_request)
    print(f"結果: {result}")
    print(f"ステータスコード: {status_code}")
