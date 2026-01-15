from datetime import datetime

from pydantic import BaseModel
from typing import Optional


class User(BaseModel):
    id: int
    name: str


class Post(BaseModel):
    id: int
    user: User
    text: str
    tags: Optional[list[str]] = []
    created_at: datetime


class Comment(BaseModel):
    post: Post
    user: User
    comment: str
    created_at: datetime


class Upvote(BaseModel):
    post: Post
    user: User
    upvote: bool


class Follow(BaseModel):
    user1: User
    user2: User
    # user1 follow user2
