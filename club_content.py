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


def load_content(path: Path) -> ClubContent:
    """Read the catalog and identify missing clips or unusable activities by name."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    narration = {}
    for line, clip in raw["narration"].items():
        if not re.fullmatch(r"[0-9a-f]{14}", clip):
            raise ValueError(f"Invalid narration clip ID for {line!r}: {clip!r}")
        narration[line] = f"audio/teacher/{clip}.mp3"

    def require_narration(location: str, *lines: str) -> None:
        for line in lines:
            if line not in narration:
                raise ValueError(f"{location} is missing narration for {line!r}")

    require_narration("Club home", raw["homePrompt"])
    learners = []
    for profile in raw["learners"]:
        name = profile["name"]
        lines = profile["teacher"]
        teacher = Teacher(
            lines["greeting"], lines["retry"], tuple(lines["correct"]), lines["finish"]
        )
        if not teacher.correct:
            raise ValueError(f"{name} requires at least one correct-answer message")
        require_narration(name, teacher.greeting, teacher.retry, teacher.finish, *teacher.correct)

        activities: list[Activity] = []
        for item in profile["games"]:
            title = item["name"]
            location = f"{name} / {title}"
            is_quiz = "rounds" in item
            if is_quiz == ("explore" in item):
                raise ValueError(f"{location} must define exactly one activity type")

            notes = item.get("learning")
            if not isinstance(notes, dict):
                raise ValueError(f"{location} requires facilitator notes")
            objective = notes.get("objective")
            observation = notes.get("observation")
            if not isinstance(objective, str) or not objective.strip():
                raise ValueError(f"{location} requires a learning objective")
            if not isinstance(observation, str) or not observation.strip():
                raise ValueError(f"{location} requires an observation prompt")
            learning = LearningNotes(objective.strip(), observation.strip())

            if is_quiz:
                rounds = []
                for number, entry in enumerate(item["rounds"], start=1):
                    round_location = f"{location}, round {number}"
                    choices = tuple(entry["choices"])
                    answer = entry["answer"]
                    if type(answer) is not int or not 0 <= answer < len(choices):
                        raise ValueError(f"{round_location} has an invalid answer index: {answer!r}")
                    if len(choices) < 2:
                        raise ValueError(f"{round_location} requires at least two choices")
                    hint = entry.get("hint")
                    require_narration(round_location, entry["prompt"])
                    if hint:
                        require_narration(round_location, hint)
                    rounds.append(QuizRound(entry["prompt"], entry["picture"], choices, answer, hint))
                if not rounds:
                    raise ValueError(f"{location} requires at least one round")
                activities.append(Quiz(title, item["icon"], learning, tuple(rounds)))
            else:
                choices = tuple(ExploreChoice(**entry) for entry in item["explore"])
                if not choices:
                    raise ValueError(f"{location} requires at least one explore choice")
                require_narration(location, item["prompt"], *(choice.message for choice in choices))
                activities.append(Explore(title, item["icon"], learning, item["prompt"], choices))

        learners.append(Learner(name, profile["icon"], profile["tint"], teacher, tuple(activities)))

    return ClubContent(raw["homePrompt"], tuple(learners), narration)
