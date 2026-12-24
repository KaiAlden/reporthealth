from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.limits import DEFAULT_CHAT_HISTORY_MESSAGES, DEFAULT_CHAT_MAX_TOKENS


# 运行配置由环境变量或 .env 注入；留空表示对应存储/密钥未配置。
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_host: str = "0.0.0.0"
    app_port: int = 8000

    redis_host: str = ""
    redis_port: int = 6379
    redis_password: str = ""
    redis_db: int = 0
    redis_ttl_seconds: int = 86400

    mysql_host: str = ""
    mysql_port: int = 3306
    mysql_user: str = ""
    mysql_password: str = ""
    mysql_database: str = ""

    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    # 追问可选独立快模型；留空沿用 LLM_MODEL。
    llm_chat_model: str = ""
    # 追问的输出 token 上限，不限制总览；正文字符上限另由服务层强制。
    llm_chat_max_tokens: int = Field(default=DEFAULT_CHAT_MAX_TOKENS, ge=64, le=4096)
    # 追问只带最近这些条历史消息，0 表示不带历史。
    chat_history_messages: int = Field(default=DEFAULT_CHAT_HISTORY_MESSAGES, ge=0, le=40)
    llm_timeout_seconds: int = 60

    @property
    def redis_configured(self) -> bool:
        # 只有显式填写主机才视为启用 Redis，纯空白字符串不算。
        return bool(self.redis_host.strip())

    @property
    def mysql_configured(self) -> bool:
        # 主机、用户、数据库名三项齐全才认为 MySQL 可用。
        return bool(
            self.mysql_host.strip()
            and self.mysql_user.strip()
            and self.mysql_database.strip()
        )

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_base_url.strip() and self.llm_model.strip())

    @property
    def mysql_dsn(self) -> str:
        password = self.mysql_password
        return (
            f"mysql+aiomysql://{self.mysql_user}:{password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    # 同进程内复用配置实例，避免每个请求重复读取 .env。
    return Settings()
