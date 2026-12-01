import os

def safe_join(root: str, user_path: str) -> str:
    """Resolve user_path inside root. A leading '/' is treated as 'relative to root'
    (virtual root), so '/data/prod/x' and 'data/prod/x' are the same file."""
    os.makedirs(root, exist_ok=True)
    root_abs = os.path.realpath(root)
    target = os.path.realpath(os.path.join(root_abs, user_path.lstrip("/")))
    if os.path.commonpath([root_abs, target]) != root_abs:
        raise ValueError(f"path traversal rejected: {user_path!r}")
    return target
