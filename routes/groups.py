import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import commit_or_raise, get_db
from models.groups import Groups
from models.notifications import Notifications
from models.user import User
from utils.exceptions import BadRequest
from utils.firebase_auth import ensure_email_verified

logger = logging.getLogger("meteormate." + __name__)

router = APIRouter()


@router.post("/create")
async def create_group(
    current_user: Annotated[User, Depends(ensure_email_verified)],
    db: Annotated[Session, Depends(get_db)],
    name: str | None = None,
):
    if current_user.group:
        raise BadRequest("You can only be part of one group")

    if not name:
        name = f"{current_user.profile.first_name}'s Roommate Group"

    db.add(
        Groups(
            name=name,
            max_members=current_user.survey.num_roommates,
            members=[current_user],
        )
    )

    commit_or_raise(db, logger, "groups", uid=current_user.id, action="create")

    return {"message": "Roommate group created successfully"}


@router.post("/invite/{targer_user_id}")
async def invite_user_to_group(
    target_user_id: str,
    current_user: Annotated[User, Depends(ensure_email_verified)],
    db: Annotated[Session, Depends(get_db)],
):
    uid = current_user.id

    if uid == target_user_id:
        raise BadRequest("You cannot invite yourself to your group")

    if not current_user.group:
        raise BadRequest("You must have a group before inviting someone")

    target_user = db.execute(
        select(User).where(User.id == target_user_id)
    ).scalar_one_or_none()
    if not target_user:
        raise BadRequest("The user you are trying to invite does not exist")

    target_user_notification = Notifications(
        user_id=target_user_id,
        title="Invite to Join Roommate Group",
        description=f"You have been invited to join the '{current_user.group.name}' roommate group!\nOnce you accept, you will be added after everyone in the group allows it.",
    )
    db.add(target_user_notification)

    commit_or_raise(
        db,
        logger,
        resource="notifications",
        uid=target_user_id,
        action="create invite notification",
    )

    return {"message": "Invite sent successfully"}
