# AGENTS.md — AI エージェント向け作業指示

このファイルは、AI コーディングエージェントがこのリポジトリで作業する際の指示です。

---

## リポジトリの役割

このリポジトリは **biome 共通仕様の Python (FastAPI) 実装** です。

- `../biome/specs/` を **Single Source of Truth** とする
- 共通仕様に準拠しつつ、Python / FastAPI のエコシステムに沿った実装を行う
- 仕様と実装の乖離が生じた場合は、以下の手順に従う:
  1. `docs/spec-deviations.md` に乖離内容・理由・影響範囲を記録する
  2. 共通仕様側の更新を提案する（biome リポジトリに Issue or PR）

---

## 技術スタック

| カテゴリ | 技術 |
|----------|------|
| 言語 | Python 3.12+ |
| Web フレームワーク | FastAPI |
| ORM | SQLAlchemy 2.x (async) |
| DB | PostgreSQL (asyncpg ドライバー) |
| マイグレーション | Alembic |
| バリデーション / シリアライゼーション | Pydantic v2 |
| リンター / フォーマッター | Ruff |
| パッケージマネージャー | uv |

---

## Python / FastAPI 固有の規約

### コーディング規約

- すべての関数・メソッドに **型ヒント** を付与する
- DB アクセスは **非同期 (async/await)** で行う — 同期的な DB アクセスは禁止
- Pydantic v2 のモデルを用いてリクエスト / レスポンスのバリデーションを行う
- SQLAlchemy 2.x の Mapped Column スタイルを使用する
- Ruff による lint / format チェックを必ず通す

### ディレクトリ構成

```
biome-python-fastapi/
├── AGENTS.md          # AI エージェント向け作業指示（このファイル）
├── CLAUDE.md          # Claude Code 用エントリーポイント
├── README.md          # プロジェクト概要
├── pyproject.toml     # プロジェクト設定・依存関係
├── app/               # アプリケーションコード
│   ├── main.py        # FastAPI アプリケーションエントリーポイント
│   ├── models/        # SQLAlchemy モデル
│   ├── schemas/       # Pydantic スキーマ
│   ├── routers/       # API ルーター
│   ├── services/      # ビジネスロジック
│   └── core/          # 設定・DB 接続・認証等
├── migrations/        # Alembic マイグレーション
├── seeds/             # シードデータ
├── tests/             # テストコード
└── docs/              # 実装固有のドキュメント
```

---

## コミットメッセージ規約

[Conventional Commits](https://www.conventionalcommits.org/) に従う：

```
<type>(<scope>): <description>
```

### type

| type | 用途 |
|------|------|
| `feat` | 新機能の追加 |
| `fix` | バグ修正 |
| `docs` | ドキュメントの追加・更新 |
| `refactor` | リファクタリング（機能変更なし） |
| `test` | テストの追加・修正 |
| `chore` | CI/CD、設定ファイル等の変更 |

### scope

- `api`, `models`, `schemas`, `auth`, `db`, `config`, `deps` など対象モジュールを指定

---

## 禁止事項

- **共通仕様からの理由なき乖離** — 仕様と異なる実装をする場合は必ず理由を明記し、仕様側を更新する
- **型ヒントの省略** — すべての関数・メソッドの引数と戻り値に型ヒントを付与する
- **同期的な DB アクセス** — DB 操作はすべて async/await を使用する
- セキュリティに関わる秘密情報（API キー、シークレット等）をコードやドキュメントに含めない
- `Any` 型の安易な使用 — 型安全性を維持する
