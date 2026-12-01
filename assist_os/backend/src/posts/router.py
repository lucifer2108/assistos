from fastapi import APIRouter, BackgroundTasks, Depends, status
from src.core.database import get_db, AsyncSession
from src.auth.models import User
from src.auth.dependencies import get_current_active_user
from src.posts.schemas import PostResponse, PostCreate
from src.posts.dependencies import valid_post_id
from src.posts.models import Post
from src.posts.service import get_aggregated_posts

router = APIRouter(prefix="/posts", tags=["Posts Content Management"])


def log_post_creation(post_id: str):
    print(f"Background Logging: Post {post_id} successfully created.")


@router.post("/", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
async def create_new_post(
    payload: PostCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    bg_tasks: BackgroundTasks = BackgroundTasks(),
) -> dict:
    new_post = Post(
        title=payload.title,
        content=payload.content,
        owner_id=current_user.id,
    )
    if db is not None and hasattr(db, "add"):
        db.add(new_post)
        await db.commit()
        await db.refresh(new_post)
    bg_tasks.add_task(log_post_creation, str(new_post.id))
    return {
        "id": new_post.id,
        "title": new_post.title,
        "content": new_post.content,
        "owner_id": new_post.owner_id,
        "creator": {"id": current_user.id, "username": current_user.username},
    }


@router.get("/", response_model=list[PostResponse])
async def list_posts(
    db: AsyncSession = Depends(get_db), limit: int = 10, offset: int = 0
) -> list[dict]:
    return await get_aggregated_posts(db, limit=limit, offset=offset)


@router.get("/{post_id}", response_model=PostResponse)
async def get_post(
    post: Post = Depends(valid_post_id), db: AsyncSession = Depends(get_db)
) -> dict:
    if db is not None and hasattr(db, "refresh"):
        await db.refresh(post, ["owner"])
    return {
        "id": post.id,
        "title": post.title,
        "content": post.content,
        "owner_id": post.owner_id,
        "creator": {"id": post.owner.id, "username": post.owner.username},
    }


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    post: Post = Depends(valid_post_id),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    if post.owner_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your post")
    if db is not None and hasattr(db, "delete"):
        await db.delete(post)
        await db.commit()
