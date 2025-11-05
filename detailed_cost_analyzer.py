#!/usr/bin/env python3
"""
Secret Manager詳細料金分析ツール
実際のコスト内訳を取得・分析する
"""

import os
import json
import logging
from datetime import datetime, timedelta
from google.cloud import secretmanager

# ログ設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SecretManagerCostAnalyzer:
    """Secret Managerの詳細コスト分析クラス"""
    
    def __init__(self, project_id: str):
        self.project_id = project_id
        self.secret_client = secretmanager.SecretManagerServiceClient()
        
    def analyze_detailed_costs(self):
        """詳細なコスト分析を実行"""
        print('=== Secret Manager 詳細コスト分析 ===')
        print()
        
        # 1. シークレットとバージョンの詳細分析
        secrets_analysis = self._analyze_secrets_and_versions()
        
        # 2. アクセスパターンの分析
        access_analysis = self._analyze_access_patterns()
        
        # 3. ローテーション分析
        rotation_analysis = self._analyze_rotations()
        
        # 4. コスト計算
        cost_breakdown = self._calculate_detailed_costs(secrets_analysis, access_analysis, rotation_analysis)
        
        return {
            'secrets': secrets_analysis,
            'access': access_analysis,
            'rotation': rotation_analysis,
            'costs': cost_breakdown
        }
    
    def _analyze_secrets_and_versions(self):
        """シークレットとバージョンの詳細分析"""
        print('🔍 シークレットとバージョンの分析...')
        
        parent = f"projects/{self.project_id}"
        secrets = list(self.secret_client.list_secrets(request={"parent": parent}))
        
        analysis = {
            'total_secrets': len(secrets),
            'total_versions': 0,
            'versions_by_secret': {},
            'locations': set(),
            'creation_dates': [],
            'state_distribution': {'ENABLED': 0, 'DISABLED': 0, 'DESTROYED': 0}
        }
        
        for secret in secrets:
            secret_name = secret.name.split('/')[-1]
            versions = list(self.secret_client.list_secret_versions(request={"parent": secret.name}))
            
            analysis['total_versions'] += len(versions)
            analysis['versions_by_secret'][secret_name] = len(versions)
            
            # ロケーション情報
            if hasattr(secret, 'replication') and secret.replication:
                if hasattr(secret.replication, 'automatic'):
                    analysis['locations'].add('automatic')
                elif hasattr(secret.replication, 'user_managed'):
                    for location in secret.replication.user_managed.replicas:
                        analysis['locations'].add(location.location)
            
            # バージョンの状態分析
            for version in versions:
                if version.state:
                    state_name = version.state.name
                    analysis['state_distribution'][state_name] = analysis['state_distribution'].get(state_name, 0) + 1
                
                if version.create_time:
                    analysis['creation_dates'].append(version.create_time)
        
        analysis['locations'] = list(analysis['locations'])
        analysis['unique_locations'] = len(analysis['locations'])
        
        print(f"   - 総シークレット数: {analysis['total_secrets']}")
        print(f"   - 総バージョン数: {analysis['total_versions']}")
        print(f"   - ロケーション数: {analysis['unique_locations']}")
        print(f"   - ロケーション: {analysis['locations']}")
        
        return analysis
    
    def _analyze_access_patterns(self):
        """アクセスパターンの分析"""
        print('📊 アクセスパターンの分析...')
        
        # 実際のアクセスログは Cloud Logging から取得する必要がある
        # ここでは推定値を計算
        
        analysis = {
            'estimated_monthly_accesses': 0,
            'access_frequency_by_program': {},
            'peak_access_times': [],
            'access_cost_estimate': 0
        }
        
        # プログラム別の推定アクセス頻度
        programs = {
            'fitbit2obsidian': 30,  # 1日1回 × 30日
            'tgtr2obsidian': 90,    # 1日3回 × 30日
            'gcal2obsidian': 90,    # 1日3回 × 30日
            'fitbit2tgtr': 90,      # 1日3回 × 30日
            'raindrop2obsidian': 120,  # 1日4回 × 30日
            'photo2dailynote': 60,   # 1日2回 × 30日
            'zulip2obsidian': 90,   # 1日3回 × 30日
        }
        
        total_accesses = sum(programs.values())
        analysis['estimated_monthly_accesses'] = total_accesses
        analysis['access_frequency_by_program'] = programs
        
        # アクセスコスト計算
        access_cost = (total_accesses / 10000) * 0.03
        analysis['access_cost_estimate'] = access_cost
        
        print(f"   - 推定月間アクセス数: {total_accesses}")
        print(f"   - 推定アクセスコスト: ${access_cost:.4f}")
        
        return analysis
    
    def _analyze_rotations(self):
        """ローテーション分析"""
        print('🔄 ローテーション分析...')
        
        analysis = {
            'estimated_monthly_rotations': 0,
            'rotation_cost_estimate': 0,
            'rotation_frequency_by_secret': {}
        }
        
        # 推定ローテーション頻度（リフレッシュトークンの更新など）
        rotation_estimates = {
            'fitbit-refresh-token': 2,  # 月2回程度
            'google-credentials': 0,    # ほぼ更新なし
            'webdav-credentials': 0,    # ほぼ更新なし
        }
        
        total_rotations = sum(rotation_estimates.values())
        analysis['estimated_monthly_rotations'] = total_rotations
        analysis['rotation_frequency_by_secret'] = rotation_estimates
        
        # ローテーションコスト計算
        rotation_cost = total_rotations * 0.05
        analysis['rotation_cost_estimate'] = rotation_cost
        
        print(f"   - 推定月間ローテーション数: {total_rotations}")
        print(f"   - 推定ローテーションコスト: ${rotation_cost:.4f}")
        
        return analysis
    
    def _calculate_detailed_costs(self, secrets_analysis, access_analysis, rotation_analysis):
        """詳細なコスト計算"""
        print('💰 詳細コスト計算...')
        
        costs = {
            'version_storage': 0,
            'access_operations': 0,
            'rotation_notifications': 0,
            'location_multiplier': 1,
            'total_monthly': 0,
            'total_daily': 0,
            'cost_breakdown_percentage': {}
        }
        
        # 1. バージョン保存コスト
        active_versions = secrets_analysis['state_distribution'].get('ENABLED', 0)
        costs['version_storage'] = active_versions * 0.06
        
        # 2. アクセスコスト
        costs['access_operations'] = access_analysis['access_cost_estimate']
        
        # 3. ローテーションコスト
        costs['rotation_notifications'] = rotation_analysis['rotation_cost_estimate']
        
        # 4. ロケーション乗数（複数リージョンの場合）
        if secrets_analysis['unique_locations'] > 1:
            costs['location_multiplier'] = secrets_analysis['unique_locations']
            costs['version_storage'] *= costs['location_multiplier']
        
        # 5. 総コスト計算
        costs['total_monthly'] = (
            costs['version_storage'] + 
            costs['access_operations'] + 
            costs['rotation_notifications']
        )
        costs['total_daily'] = costs['total_monthly'] / 30
        
        # 6. コスト内訳の割合
        if costs['total_monthly'] > 0:
            costs['cost_breakdown_percentage'] = {
                'version_storage': (costs['version_storage'] / costs['total_monthly']) * 100,
                'access_operations': (costs['access_operations'] / costs['total_monthly']) * 100,
                'rotation_notifications': (costs['rotation_notifications'] / costs['total_monthly']) * 100
            }
        
        print(f"   - バージョン保存コスト: ${costs['version_storage']:.2f}/月")
        print(f"   - アクセスコスト: ${costs['access_operations']:.2f}/月")
        print(f"   - ローテーションコスト: ${costs['rotation_notifications']:.2f}/月")
        print(f"   - 総月額コスト: ${costs['total_monthly']:.2f}")
        print(f"   - 総日額コスト: ${costs['total_daily']:.2f}")
        
        return costs
    
    def get_billing_recommendations(self, analysis_result):
        """コスト最適化の推奨事項"""
        print()
        print('💡 コスト最適化の推奨事項:')
        
        costs = analysis_result['costs']
        
        # バージョン保存コストが高い場合
        if costs['cost_breakdown_percentage'].get('version_storage', 0) > 70:
            print('1. バージョン保存コストが高すぎます')
            print('   - 不要なバージョンを削除してください')
            print('   - バージョン保持数を最小限にしてください')
        
        # アクセスコストが高い場合
        if costs['cost_breakdown_percentage'].get('access_operations', 0) > 30:
            print('2. アクセスコストが高すぎます')
            print('   - TTLキャッシュを延長してください')
            print('   - 実行頻度を最適化してください')
        
        # ローテーションコストが高い場合
        if costs['cost_breakdown_percentage'].get('rotation_notifications', 0) > 20:
            print('3. ローテーションコストが高すぎます')
            print('   - 不要なローテーションを削減してください')
        
        print()
        print('📊 詳細なコスト内訳の確認方法:')
        print('1. Google Cloud Console > 課金 > 費用内訳')
        print('2. Cloud Billing API を使用した自動分析')
        print('3. Cost Management ツールでの監視')

def main():
    project_id = os.environ.get('GCP_PROJECT', 'your-project-id-here')
    
    analyzer = SecretManagerCostAnalyzer(project_id)
    result = analyzer.analyze_detailed_costs()
    analyzer.get_billing_recommendations(result)
    
    # 結果をJSONファイルに保存
    with open('secret_manager_cost_analysis.json', 'w') as f:
        json.dump(result, f, indent=2, default=str)
    
    print(f"📄 詳細分析結果を secret_manager_cost_analysis.json に保存しました")

if __name__ == "__main__":
    main()
