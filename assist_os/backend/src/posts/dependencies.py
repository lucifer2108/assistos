from fastapi import Depends, HTTPException, status
from src.core.database import get_db, AsyncSession
from src.posts.models import Post
import uuid

DbSessionDep = AsyncSession
PostDep = Post


async def valid_post_id(post_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> Post:
    post = await db.get(Post, post_id) if db is not None and hasattr(db, "get") else None
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    return post
