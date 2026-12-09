"""Render the playable screens and resolve choices from the club's bundled content."""

from collections.abc import Iterator
from dataclasses import dataclass, replace
from html import escape

from club_content import Activity, ClubContent, Explore, Learner, Quiz


@dataclass(frozen=True)
class View:
    html: str
    prompt_audio: str | None
    audio: str | None
    focus: str = "h1"
    feedback: str = ""


def button(
    markup: str,
    css_class: str,
    destination: str = "",
    *,
    tint: str | None = None,
    disabled: bool = False,
    hidden: bool = False,
) -> str:
    action = f' data-view="{escape(destination)}"' if destination else ""
    style = f' style="--tint: {escape(tint)}"' if tint else ""
    state = (" disabled" if disabled else "") + (" hidden" if hidden else "")
    return f'<button class="{css_class}" type="button"{action}{style}{state}>{markup}</button>'


def card(name: str, icon: str, tint: str, destination: str) -> str:
    label = (
        f'<span class="icon" aria-hidden="true">{escape(icon)}</span>'
        f'<strong>{escape(name)}</strong>'
    )
    return button(label, "card", destination, tint=tint)


def picture_markup(token: str) -> str:
    # A prefix selects a CSS drawing or size. The text after a pipe is its spoken label.
    display, _, label = token.partition("|")
    kind, _, value = display.partition(":")
    if kind == "shape" and value in {"circle", "square", "triangle"}:
        return f'<span class="shape {value}" role="img" aria-label="{value}"></span>'
    if kind == "place" and value in {"on", "under", "beside"}:
        return (
            f'<span class="position position-{value}" role="img" aria-label="{escape(label)}">'
            '<span aria-hidden="true">🧸</span><span aria-hidden="true">📦</span></span>'
        )
    if kind in {"small", "large"}:
        return f'<span class="size-{kind}" role="img" aria-label="{escape(label)}">{escape(value)}</span>'
    if label:
        return f'<span role="img" aria-label="{escape(label)}">{escape(display)}</span>'
    return escape(display)


def home_screen(content: ClubContent) -> View:
    prompt = content.home_prompt
    cards = "".join(
        card(learner.name, learner.icon, learner.tint, f"learner/{index}")
        for index, learner in enumerate(content.learners)
    )
    return View(f"""
      <section class="hero">
        <span class="spark left" aria-hidden="true">✦</span>
        <span class="spark right" aria-hidden="true">✷</span>
        <h1 tabindex="-1">Little Learning <span>Club</span></h1>
        <p>{escape(prompt)}</p>
      </section>
      <div class="grid menu">{cards}</div>
      {button("Facilitator guide", "utility guide-link", "guide")}
    """, content.narration[prompt], audio=None)


def guide_screen(content: ClubContent) -> View:
    sections = []
    for learner in content.learners:
        activities = "".join(
            f"""
            <li>
              <h3>{escape(game.name)}</h3>
              <p><strong>Objective</strong> {escape(game.learning.objective)}</p>
              <p><strong>Observe</strong> {escape(game.learning.observation)}</p>
            </li>
            """
            for game in learner.games
        )
        sections.append(f"""
          <section>
            <h2>{escape(learner.name)}’s activities</h2>
            <ul class="guide-activities">{activities}</ul>
          </section>
        """)

    return View(f"""
      {button("Back to the club", "back", "home")}
      <article class="guide">
        <h1 class="section-title" tabindex="-1">Facilitator guide</h1>
        <section>
          <h2>Facilitate a session</h2>
          <ol>
            <li>Offer a choice of activities. Let the learner decide when to repeat, pause, or stop.</li>
            <li>Give the learner time to respond. Replay directions or model one example when needed.</li>
            <li>Invite the learner to show how they decided. Accept speech, pointing, or a gesture.</li>
          </ol>
          <p>Use observations to decide what to practice next. Check a skill with a new
          example before drawing conclusions about what the learner can do independently.</p>
        </section>
        {"".join(sections)}
      </article>
    """, prompt_audio=None, audio=None)


def learner_screen(content: ClubContent, learner: Learner, learner_path: str) -> View:
    greeting = content.narration[learner.teacher.greeting]
    cards = "".join(
        card(
            game.name, game.icon, learner.tint,
            game_start(f"{learner_path}/game/{index}", game),
        )
        for index, game in enumerate(learner.games)
    )
    return View(f"""
      {button("Choose a player", "back", "home")}
      <section class="hero">
        <span class="spark right" aria-hidden="true">✦</span>
        <h1 tabindex="-1">Hi, {escape(learner.name)}!</h1>
        <p>What do you want to play today?</p>
      </section>
      <div class="grid menu">{cards}</div>
    """, greeting, audio=greeting)


def game_start(path: str, game: Activity) -> str:
    return f"{path}/round/0" if isinstance(game, Quiz) else path


def game_screen(
    content: ClubContent,
    learner: Learner,
    game: Activity,
    learner_path: str,
    prompt: str,
    body: str,
    *,
    focus: str = "h1",
    feedback: str = "",
) -> View:
    back = button(f'{escape(learner.name)}’s games', "back", f"{learner_path}/back")
    listen = button('<span aria-hidden="true">🔊</span> Say it again', "listen")
    return View(f"""
      {back}
      <section class="play" style="--tint: {escape(learner.tint)}">
        <h1 class="section-title" tabindex="-1">{escape(game.name)}</h1>
        <p class="prompt">{escape(prompt)}</p>
        {listen}
        {body}
      </section>
    """, content.narration[prompt], content.narration[feedback or prompt], focus, feedback)


def explore_screen(
    content: ClubContent,
    learner: Learner,
    game: Explore,
    learner_path: str,
    path: str,
    selected: int | None = None,
) -> View:
    cards = "".join(
        button(
            f'<span class="icon" aria-hidden="true">{escape(choice.icon)}</span>'
            f'{escape(choice.label)}',
            "choice",
            f"{path}/choice/{index}",
        )
        for index, choice in enumerate(game.choices)
    )
    prompt = game.prompt
    feedback = "" if selected is None else game.choices[selected].message
    focus = "h1" if selected is None else f".choice:nth-child({selected + 1})"
    body = f'<div class="grid">{cards}</div><p class="feedback">{escape(feedback)}</p>'
    return game_screen(
        content, learner, game, learner_path, prompt, body, focus=focus, feedback=feedback
    )


def quiz_screen(
    content: ClubContent,
    learner: Learner,
    game: Quiz,
    learner_path: str,
    path: str,
    index: int,
    selected: int | None = None,
) -> View:
    round_data = game.rounds[index]
    teacher = learner.teacher
    round_path = f"{path}/round/{index}"
    last = index == len(game.rounds) - 1
    correct = selected == round_data.answer
    feedback = ""
    focus = "h1"
    if correct:
        feedback = teacher.correct[index % len(teacher.correct)]
        focus = ".next"
    elif selected is not None:
        feedback = round_data.hint or teacher.retry
        focus = f".choice:nth-child({selected + 1})"

    choices = "".join(
        button(
            picture_markup(option),
            "choice correct" if correct and option_index == selected else "choice",
            f"{round_path}/choice/{option_index}",
            disabled=correct,
        )
        for option_index, option in enumerate(round_data.choices)
    )
    picture = round_data.picture
    illustration = f'<div class="picture">{picture_markup(picture)}</div>' if picture else ""
    next_button = button(
        "Finish game" if last else "Next question",
        "next",
        f"{path}/finish" if last else f"{path}/round/{index + 1}",
        hidden=not correct,
    )
    prompt = round_data.prompt
    body = f"""
      {illustration}
      <div class="grid" style="--columns: {len(round_data.choices)}">{choices}</div>
      <p class="feedback">{escape(feedback)}</p>
      {next_button}
    """
    return game_screen(
        content, learner, game, learner_path, prompt, body, focus=focus, feedback=feedback
    )


def activity_views(
    content: ClubContent, learner: Learner, game: Activity, learner_path: str, path: str,
) -> Iterator[tuple[str, View]]:
    """Enumerate the entry, response, and completion screens for one activity."""
    if isinstance(game, Explore):
        yield path, explore_screen(content, learner, game, learner_path, path)
        for choice in range(len(game.choices)):
            yield f"{path}/choice/{choice}", explore_screen(
                content, learner, game, learner_path, path, choice
            )
        return

    for index, question in enumerate(game.rounds):
        round_path = f"{path}/round/{index}"
        yield round_path, quiz_screen(content, learner, game, learner_path, path, index)
        for choice in range(len(question.choices)):
            yield f"{round_path}/choice/{choice}", quiz_screen(
                content, learner, game, learner_path, path, index, choice
            )

    again = button("Play again", "next again", game_start(path, game))
    yield f"{path}/finish", game_screen(
        content, learner, game, learner_path, learner.teacher.finish,
        f'<div class="picture" aria-hidden="true">🌟</div>{again}',
    )


def build_views(content: ClubContent) -> dict[str, View]:
    """Use a single catalog of destinations for navigation and offline play."""
    views = {"home": home_screen(content), "guide": guide_screen(content)}
    for learner_index, learner in enumerate(content.learners):
        learner_path = f"learner/{learner_index}"
        menu = learner_screen(content, learner, learner_path)
        views[learner_path] = menu
        views[f"{learner_path}/back"] = replace(menu, audio=None)
        for game_index, game in enumerate(learner.games):
            path = f"{learner_path}/game/{game_index}"
            views.update(activity_views(content, learner, game, learner_path, path))
    return views
