from uuid import uuid4

def new_id(prefix: str = "run") -> str:
    return f"{prefix}_{uuid4().hex}"
