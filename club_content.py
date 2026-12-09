"""Load and validate the activity catalog before the club starts."""

import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class QuizRound:
    prompt: str
    picture: str
    choices: tuple[str, ...]
    answer: int
    hint: str | None = None


@dataclass(frozen=True)
class ExploreChoice:
    icon: str
    label: str
    message: str


@dataclass(frozen=True)
class LearningNotes:
    objective: str
    observation: str


@dataclass(frozen=True)
class Quiz:
    name: str
    icon: str
    learning: LearningNotes
    rounds: tuple[QuizRound, ...]


@dataclass(frozen=True)
class Explore:
    name: str
    icon: str
    learning: LearningNotes
    prompt: str
    choices: tuple[ExploreChoice, ...]


Activity = Quiz | Explore


@dataclass(frozen=True)
class Teacher:
    greeting: str
    retry: str
    correct: tuple[str, ...]
    finish: str


@dataclass(frozen=True)
class Learner:
    name: str
    icon: str
    tint: str
    teacher: Teacher
    games: tuple[Activity, ...]


@dataclass(frozen=True)
class ClubContent:
    home_prompt: str
    learners: tuple[Learner, ...]
    narration: dict[str, str]


def required_text(value: object, location: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(location)
    return value.strip()


def read_notes(item: dict, location: str) -> LearningNotes:
    notes = item.get("learning")
    if not isinstance(notes, dict):
        raise ValueError(f"{location} requires facilitator notes")
    return LearningNotes(
        required_text(notes.get("objective"), f"{location} requires a learning objective"),
        required_text(notes.get("observation"), f"{location} requires an observation prompt"),
    )


def require_recordings(narration: dict[str, str], location: str, *lines: str) -> None:
    for line in lines:
        if line not in narration:
            raise ValueError(f"{location} is missing narration for {line!r}")


def read_round(entry: dict, location: str, narration: dict[str, str]) -> QuizRound:
    choices = entry["choices"]
    if not isinstance(choices, list) or len(choices) < 2:
        raise ValueError(f"{location} requires at least two choices")
    if any(not isinstance(choice, str) or not choice.strip() for choice in choices):
        raise ValueError(f"{location} requires a label for each choice")
    if len(set(choices)) != len(choices):
        raise ValueError(f"{location} contains duplicate choices")
    answer = entry["answer"]
    if type(answer) is not int or not 0 <= answer < len(choices):
        raise ValueError(f"{location} has an invalid answer index: {answer!r}")

    hint = entry.get("hint")
    require_recordings(narration, location, entry["prompt"])
    if hint:
        require_recordings(narration, location, hint)
    return QuizRound(entry["prompt"], entry["picture"], tuple(choices), answer, hint)


def read_activity(item: dict, learner: str, narration: dict[str, str]) -> Activity:
    title = item["name"]
    location = f"{learner} / {title}"
    if ("rounds" in item) == ("explore" in item):
        raise ValueError(f"{location} must define exactly one activity type")
    notes = read_notes(item, location)
    if "rounds" in item:
        rounds = tuple(
            read_round(entry, f"{location}, round {number}", narration)
            for number, entry in enumerate(item["rounds"], start=1)
        )
        if not rounds:
            raise ValueError(f"{location} requires at least one round")
        return Quiz(title, item["icon"], notes, rounds)

    choices = tuple(ExploreChoice(**entry) for entry in item["explore"])
    if not choices:
        raise ValueError(f"{location} requires at least one explore choice")
    require_recordings(narration, location, item["prompt"], *(choice.message for choice in choices))
    return Explore(title, item["icon"], notes, item["prompt"], choices)


def read_learner(profile: dict, narration: dict[str, str]) -> Learner:
    name = required_text(profile["name"], "Learner requires a name")
    tint = profile["tint"]
    if not isinstance(tint, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", tint):
        raise ValueError(f"{name}: expected a six-digit hex tint")
    lines = profile["teacher"]
    teacher = Teacher(lines["greeting"], lines["retry"], tuple(lines["correct"]), lines["finish"])
    if not teacher.correct:
        raise ValueError(f"{name} requires at least one correct-answer message")
    require_recordings(narration, name, teacher.greeting, teacher.retry, teacher.finish, *teacher.correct)
    activities = tuple(read_activity(item, name, narration) for item in profile["games"])
    return Learner(name, profile["icon"], tint, teacher, activities)


def load_content(path: Path) -> ClubContent:
    """Validate the catalog before rendering either the live or the offline edition."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    narration = {}
    for line, clip in raw["narration"].items():
        if not re.fullmatch(r"[0-9a-f]{14}", clip):
            raise ValueError(f"Invalid narration clip ID for {line!r}: {clip!r}")
        narration[line] = f"audio/teacher/{clip}.mp3"
    require_recordings(narration, "Club home", raw["homePrompt"])
    learners = tuple(read_learner(profile, narration) for profile in raw["learners"])
    return ClubContent(raw["homePrompt"], learners, narration)
