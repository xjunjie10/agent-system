from functools import lru_cache

from langchain_openai import OpenAIEmbeddings

from app.core.config import get_settings


@lru_cache()
def get_embeddings() -> OpenAIEmbeddings:
    """获取嵌入模型实例（通过 OpenAI 兼容 API 调用，无需本地下载）。
    MOCK_MODE=true 时返回 MockEmbeddings，不调用外部 API。"""
    settings = get_settings()

    # Mock 模式：返回本地模拟嵌入，不调用外部 API
    if settings.MOCK_MODE:
        from app.mock.embeddings import MockEmbeddings
        return MockEmbeddings()

    if not settings.EMBEDDING_API_KEY:
        raise ValueError(
            "EMBEDDING_API_KEY 未配置。请设置系统环境变量 QWEN_API_KEY"
            "（会由 config.py 校验器自动映射），或在 .env 中直接填写 EMBEDDING_API_KEY。\n"
            "默认使用千问 maas 聚合端点，也兼容任何 OpenAI 兼容的嵌入服务。"
        )

    return OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        api_key=settings.EMBEDDING_API_KEY,
        base_url=settings.EMBEDDING_BASE_URL,
        chunk_size=10,  # DashScope 对 batch 大小有限制
        check_embedding_ctx_length=False,  # 禁用自动分块，避免格式问题
    )
