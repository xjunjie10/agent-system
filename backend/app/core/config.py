from functools import lru_cache
from typing import List

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 演示/开发默认 JWT 密钥。ENVIRONMENT=production 时启动会强制要求更换。
DEFAULT_JWT_SECRET = "agent-system-secret-key-change-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # PostgreSQL
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DATABASE: str = "agent_system"

    # 运行环境：development（默认）/ production（启动强制校验安全默认值）
    ENVIRONMENT: str = "development"

    # JWT
    JWT_SECRET_KEY: str = DEFAULT_JWT_SECRET

    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0
    REDIS_MAX_CONNECTIONS: int = 50

    # LLM（OpenAI 兼容接口，支持 DeepSeek / Kimi / GLM / Qwen / MiniMax 等任意平台）
    LLM_PROVIDER: str = "deepseek"  # 仅用于日志展示，不再决定 base_url
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.deepseek.com/v1"
    LLM_MODEL: str = "deepseek-flash"
    # 统一密钥入口：优先读系统环境变量 DEEPSEEK_API_KEY，LLM_API_KEY 保留兼容
    DEEPSEEK_API_KEY: str = ""

    # 校验 LLM（跨模型谬误核查用；留空则回落主 LLM）
    # 建议配置为与生成模型不同厂商/模型，降低"自评偏差"
    VERIFIER_LLM_API_KEY: str = ""
    VERIFIER_LLM_BASE_URL: str = ""
    VERIFIER_LLM_MODEL: str = ""

    # Agent 工具调用（tool-calling）开关
    # 默认开启：Generation 可用检索/计算器/标准查询/图谱查询，Review 可核查断言与标准条款。
    # MOCK_MODE=true 时同样走工具循环（MockLLM 返回预设 tool_call，工具本地真实执行）。
    # 置 false 后全面回落纯 prompt 流程。
    USE_AGENT_TOOLS: bool = True
    AGENT_TOOL_MAX_ROUNDS: int = 3

    # 多智能体对抗辩论（审核纠偏节点内：质疑者 Critic / 辩护者 Defender / 裁决者 Judge）
    # DEBATE_MAX_ROUNDS=0 时完全退化为单轮双视角审查（行为与引入辩论前一致，可作消融对照）。
    DEBATE_ENABLED: bool = True
    DEBATE_MAX_ROUNDS: int = 2

    # finalize 节点全路径批量生成的并发度（各节点资源/试题并行，信号量限流）
    FINALIZE_CONCURRENCY: int = 3

    # Mock 严苛审核模式（仅 MOCK_MODE 下生效）：审查恒报 critical 问题、首次修正验证判
    # unresolved，强制走一轮"打回重生成"，用于演示审核回环与对抗辩论。
    MOCK_STRICT_REVIEW: bool = False

    # 嵌入模型 API（OpenAI 兼容接口，千问 maas 聚合端点）
    EMBEDDING_BASE_URL: str = "https://maas.qianwenaiapi.com/compatible-mode/v1"
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_MODEL: str = "qwen3.7-text-embedding-flash"
    # 统一密钥入口：优先读系统环境变量 QWEN_API_KEY，EMBEDDING_API_KEY 保留兼容
    QWEN_API_KEY: str = ""

    # ChromaDB
    CHROMA_PERSIST_DIR: str = "./chroma_db"

    # 知识库开关
    ENABLE_KNOWLEDGE_BASE: bool = True

    # 知识库目录（多个目录用逗号分隔，相对于 backend 目录）
    KNOWLEDGE_BASE_DIRS: str = "../knowledge-base/cnc_domain"

    # Mock 模式（MOCK_MODE=true 时所有 LLM/嵌入调用返回本地模拟数据，不访问外部 API）
    MOCK_MODE: bool = False

    # 测试数据库 URL（非空时覆盖 DATABASE_URL property，用于 e2e 测试的 SQLite 内存库）
    TEST_DATABASE_URL: str = ""

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:3001"]

    @property
    def DATABASE_URL(self) -> str:
        if self.TEST_DATABASE_URL:
            return self.TEST_DATABASE_URL
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DATABASE}"
        )

    @property
    def REDIS_URL(self) -> str:
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @model_validator(mode="after")
    def _check_production_secrets(self) -> "Settings":
        """生产环境安全卡口：拒绝使用演示默认密钥启动（演示/开发不受影响）。"""
        if self.ENVIRONMENT == "production" and self.JWT_SECRET_KEY == DEFAULT_JWT_SECRET:
            raise ValueError(
                "ENVIRONMENT=production 下必须更换 JWT_SECRET_KEY（当前仍为演示默认值）。"
                "请在环境变量或 .env 中设置强随机密钥后重启。"
            )
        return self

    @model_validator(mode="after")
    def _apply_shared_deepseek_key(self) -> "Settings":
        """统一密钥入口：系统环境变量 DEEPSEEK_API_KEY 优先，LLM_API_KEY 保留兼容回退。"""
        if self.DEEPSEEK_API_KEY:
            self.LLM_API_KEY = self.DEEPSEEK_API_KEY
        return self

    @model_validator(mode="after")
    def _apply_shared_qwen_key(self) -> "Settings":
        """统一密钥入口：系统环境变量 QWEN_API_KEY 优先，EMBEDDING_API_KEY 保留兼容回退。"""
        if self.QWEN_API_KEY:
            self.EMBEDDING_API_KEY = self.QWEN_API_KEY
        return self


@lru_cache()
def get_settings() -> Settings:
    return Settings()
