class AppError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class ConfigError(AppError):
    def __init__(self, message: str):
        super().__init__(503, message)


class NotFoundError(AppError):
    def __init__(self, message: str):
        super().__init__(400, message)
