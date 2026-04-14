# biome-python-fastapi — Python (FastAPI) 実装

## 概要

[biome](../biome/) 共通仕様の Python + FastAPI による実装リポジトリです。

biome プロジェクトは、同一の仕様を複数の言語・フレームワークで実装し、比較可能にすることを目的としています。このリポジトリはその Python (FastAPI) 実装です。

---

## 技術スタック

| カテゴリ | 技術 | バージョン |
|----------|------|-----------|
| 言語 | Python | 3.12+ |
| Web フレームワーク | FastAPI | latest |
| ORM | SQLAlchemy | 2.x (async) |
| マイグレーション | Alembic | latest |
| DB | PostgreSQL | 16+ |
| バリデーション | Pydantic | v2 |
| パッケージマネージャー | uv | latest |
| リンター / フォーマッター | Ruff | latest |

---

## 共通仕様

以下の共通仕様に準拠して実装を行います。仕様は `../biome/specs/` を Single Source of Truth とします。

| 仕様 | ファイル |
|------|---------|
| ドメインモデル | [domain-model.md](../biome/specs/domain-model.md) |
| DB スキーマ | [db-schema.md](../biome/specs/db-schema.md) |
| 認証フロー | [auth-flow.md](../biome/specs/auth-flow.md) |
| API 定義 (OpenAPI) | [api-openapi.yaml](../biome/specs/api-openapi.yaml) |
| API 規約 | [api-conventions.md](../biome/specs/api-conventions.md) |

---

## ディレクトリ構成

```
biome-python-fastapi/
├── app/               # アプリケーションコード
│   ├── main.py        # FastAPI エントリーポイント
│   ├── models/        # SQLAlchemy モデル
│   ├── schemas/       # Pydantic スキーマ
│   ├── routers/       # API ルーター
│   ├── services/      # ビジネスロジック
│   └── core/          # 設定・DB 接続・認証等
├── migrations/        # Alembic マイグレーション
├── seeds/             # シードデータ
├── tests/             # テストコード
├── docs/              # 実装固有のドキュメント
├── AGENTS.md          # AI エージェント向け作業指示
├── CLAUDE.md          # Claude Code 用エントリーポイント
└── README.md          # このファイル
```

---

## セットアップ手順

> TBD — 環境構築手順を追記予定

---

## 開発コマンド

> TBD — 開発で使用するコマンド一覧を追記予定
