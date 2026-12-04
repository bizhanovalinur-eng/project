import re

from pydantic import BaseModel, Field


PROFILE_PATTERN = r"^[A-Za-z0-9_-]{2,32}$"
KEY_PATTERN = r"^[A-Za-z0-9_]{1,24}$"
COMMAND_PATTERN = r'^[A-Za-z0-9_+\-./ *"=;,]+$'


class ProfileCreate(BaseModel):

    name: str = Field(min_length=2, max_length=32, pattern=PROFILE_PATTERN)
    sensitivity: float = Field(default=2.0, ge=0.1, le=10.0, allow_inf_nan=False)
    binds: dict[str, str] = Field(default_factory=dict)
    extras: list[str] = Field(default_factory=list)


class ProfileUpdate(BaseModel):

    sensitivity: float = Field(ge=0.1, le=10.0, allow_inf_nan=False)
    binds: dict[str, str]
    extras: list[str]


class ProfileResponse(ProfileUpdate):

    name: str


def validate_profile_commands(binds: dict[str, str], extras: list[str]) -> str | None:
    for key, command in binds.items():
        if not re.fullmatch(KEY_PATTERN, key):
            return f"Некорректная клавиша: {key}"
        if not valid_command(command):
            return f"Некорректная команда для клавиши {key}"

    for index, command in enumerate(extras, start=1):
        if not valid_command(command):
            return f"Некорректная дополнительная команда №{index}"
    return None


def valid_command(command: str) -> bool:
    command = command.strip()
    return bool(
        command
        and "\n" not in command
        and "\r" not in command
        and re.fullmatch(COMMAND_PATTERN, command)
        and command.count('"') % 2 == 0
    )
