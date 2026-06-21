"""User profile routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from ...schemas import UserCreateRequest, UserResponse
from ...store import store

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreateRequest) -> UserResponse:
    user = store.create_user(
        name=payload.name,
        height_cm=payload.height_cm,
        handedness=payload.handedness,
        weight_kg=payload.weight_kg,
    )
    return UserResponse(
        id=user.id,
        name=user.name,
        height_cm=user.height_cm,
        handedness=user.handedness,
        weight_kg=user.weight_kg,
        created_at=user.created_at,
    )


@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: str) -> UserResponse:
    user = store.get_user(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")
    return UserResponse(
        id=user.id,
        name=user.name,
        height_cm=user.height_cm,
        handedness=user.handedness,
        weight_kg=user.weight_kg,
        created_at=user.created_at,
    )
