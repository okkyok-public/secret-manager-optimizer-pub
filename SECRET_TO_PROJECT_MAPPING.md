# Secret Manager ↔ プロジェクト対応表

## 📋 各プロジェクトが使用しているシークレット

### ✅ Secret Manager必須（維持）

#### 1. fitbit-refresh-token
- **プロジェクト**: fitbit2obsidian, fitbit2tgtr
- **用途**: Fitbit API リフレッシュトークン（自動更新される）
- **理由**: 環境変数では管理不可（プログラムが自動更新するため）
- **アクション**: ✅ Secret Manager維持

---

### ❌ Secret Manager削除可能（環境変数化）

#### 2. WEBDAV_BASE_URL, WEBDAV_USERNAME, WEBDAV_PASSWORD
- **プロジェクト**: 
  - raindrop2obsidian
  - photo2dailynote
  - zulip2obsidian
- **用途**: WebDAV接続認証情報（固定値）
- **理由**: 固定値なので環境変数で十分
- **アクション**: 
  - ❌ Secret Manager削除
  - ✅ 各プロジェクトのdeploy.shで環境変数化

#### 3. WEBDAV_BASE_URL_2, WEBDAV_USERNAME_2, WEBDAV_PASSWORD_2
- **プロジェクト**: 未使用または削除予定
- **用途**: WebDAV接続認証情報（2つ目）
- **アクション**: ❌ Secret Manager削除

#### 4. EVERNOTE_ACCESS_TOKEN, EVERNOTE_CONSUMER_KEY, EVERNOTE_CONSUMER_SECRET
- **プロジェクト**: 不明（使用されていない可能性）
- **用途**: Evernote API認証情報
- **アクション**: ❌ Secret Manager削除（使用確認後）

#### 5. gcal-obsidian-key
- **プロジェクト**: なし（gcal2obsidian削除済み）
- **用途**: Google Calendar認証キー
- **アクション**: ❌ Secret Manager削除

---

## 🗑️ 削除対象まとめ

| シークレット名 | プロジェクト | アクション |
|---------------|------------|-----------|
| fitbit-refresh-token | fitbit2obsidian, fitbit2tgtr | ✅ 維持（必須） |
| WEBDAV_BASE_URL | raindrop2obsidian, photo2dailynote, zulip2obsidian | ❌ 削除 |
| WEBDAV_USERNAME | raindrop2obsidian, photo2dailynote, zulip2obsidian | ❌ 削除 |
| WEBDAV_PASSWORD | raindrop2obsidian, photo2dailynote, zulip2obsidian | ❌ 削除 |
| WEBDAV_BASE_URL_2 | 未使用 | ❌ 削除 |
| WEBDAV_USERNAME_2 | 未使用 | ❌ 削除 |
| WEBDAV_PASSWORD_2 | 未使用 | ❌ 削除 |
| EVERNOTE_ACCESS_TOKEN | 未使用 | ❌ 削除 |
| EVERNOTE_CONSUMER_KEY | 未使用 | ❌ 削除 |
| EVERNOTE_CONSUMER_SECRET | 未使用 | ❌ 削除 |
| gcal-obsidian-key | 削除済み | ❌ 削除 |

**削除数**: 10個  
**必要最小限**: 1個（fitbit-refresh-tokenのみ）  
**削減コスト**: 約 $0.60/月（約90円）

