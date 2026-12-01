from typing import Any
import uuid

try:
    from sqlalchemy.ext.asyncio import AsyncSession
    from sqlalchemy import select, desc
    from src.posts.models import Post
    from src.auth.models import User
except ImportError:
    AsyncSession = Any  # type: ignore


async def get_aggregated_posts(
    db: AsyncSession, limit: int = 10, offset: int = 0
) -> list[dict[str, Any]]:
    """
    Cross-dialect relational aggregation (works identically on PostgreSQL and SQLite test DBs).
    """
    select_query = (
        select(
            Post.id,
            Post.title,
            Post.content,
            Post.owner_id,
            User.id.label("creator_id"),
            User.username.label("creator_username"),
        )
        .select_from(Post)
        .join(User, Post.owner_id == User.id)
        .limit(limit)
        .offset(offset)
        .order_by(desc(Post.id))
    )

    result = await db.execute(select_query)
    rows = []
    for row in result:
        m = row._mapping
        rows.append({
            "id": m["id"],
            "title": m["title"],
            "content": m["content"],
            "owner_id": m["owner_id"],
            "creator": {
                "id": m["creator_id"],
                "username": m["creator_username"],
            },
        })
    return rows


async def get_post_by_id(db: AsyncSession, post_id: uuid.UUID):
    return await db.get(Post, post_id)
