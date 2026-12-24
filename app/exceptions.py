# 业务异常基类：code 同时作为返回给前端的 HTTP 状态码。
class AppError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class ConfigError(AppError):
    # 缺少存储或模型配置时使用 503，提示服务尚未就绪。
    def __init__(self, message: str):
        super().__init__(503, message)


class NotFoundError(AppError):
    # 找不到会话或前置总览时使用 400，保持现有接口错误码约定。
    def __init__(self, message: str):
        super().__init__(400, message)
