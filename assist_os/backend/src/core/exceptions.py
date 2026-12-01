from fastapi import HTTPException, status


class BaseAPIException(HTTPException):
    """Base exception for all domain-specific errors."""
    pass


class ResourceNotFoundException(BaseAPIException):
    def __init__(self, detail: str = "Resource not found"):
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


class AuthorizationException(BaseAPIException):
    def __init__(self, detail: str = "Not authorized to access this resource"):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)
