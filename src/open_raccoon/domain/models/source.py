from enum import StrEnum

from pydantic import BaseModel, ConfigDict

MANUAL_SOURCE = "Manual"


class FinalAction(StrEnum):
    OPEN_PULL_REQUEST = "open_pull_request"
    COMMENT_ON_SOURCE = "comment_on_source"
    WRITE_REPORT = "write_report"


class Source(BaseModel):
    """Where proposals come from, and which steps wait for the user."""

    model_config = ConfigDict(frozen=True)

    name: str
    approve_start: bool
    approve_finish: bool
    final_action: FinalAction


def new_source(name: str) -> Source:
    # Tasks typed by the user need no start approval; everything else asks by default.
    return Source(
        name=name,
        approve_start=name != MANUAL_SOURCE,
        approve_finish=True,
        final_action=FinalAction.OPEN_PULL_REQUEST,
    )
