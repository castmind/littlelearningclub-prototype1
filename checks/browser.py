"""Check the complete activity catalog and an offline session in Chromium."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
LEARNERS = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))["learners"]


def click(page: Page, name: str) -> None:
    page.get_by_role("button", name=name, exact=True).click()


def check_game(page: Page, learner: dict, game: dict) -> None:
    click(page, game["name"])
    expect(page.get_by_role("heading", name=game["name"], exact=True)).to_be_visible()
    if "rounds" in game:
        for number, question in enumerate(game["rounds"], start=1):
            choices = page.locator(".choice")
            expect(page.locator(".prompt")).to_have_text(question["prompt"])
            choices.nth((question["answer"] + 1) % len(question["choices"])).click()
            expect(page.locator(".feedback")).to_have_text(question.get("hint", learner["teacher"]["retry"]))
            expect(page.locator(".next")).to_be_hidden()
            choices.nth(question["answer"]).click()
            expect(page.locator(".choice.correct")).to_be_disabled()
            expect(page.locator(".next")).to_be_focused()
            click(page, "Finish game" if number == len(game["rounds"]) else "Next question")
        click(page, "Play again")
        expect(page.locator(".prompt")).to_have_text(game["rounds"][0]["prompt"])
    else:
        for choice in game["explore"]:
            click(page, choice["label"])
            expect(page.locator(".feedback")).to_have_text(choice["message"])
    click(page, f"{learner['name']}’s games")


def run(url: str, chromium: str | None) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium)
        context = browser.new_context()
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        page.wait_for_function("Boolean(navigator.serviceWorker.controller)")
        page.get_by_role("heading", name="Little Learning Club").focus()
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name=LEARNERS[0]["name"])).to_be_focused()
        for learner in LEARNERS:
            click(page, learner["name"])
            for game in learner["games"]:
                check_game(page, learner, game)
            click(page, "Choose a player")
        click(page, "Sound on")
        page.reload()
        expect(page.get_by_role("button", name="Sound off")).to_have_attribute("aria-pressed", "false")

        page.set_viewport_size({"width": 320, "height": 700})
        context.set_offline(True)
        page.reload()
        click(page, "Facilitator guide")
        expect(page.locator(".guide h3")).to_have_count(sum(len(p["games"]) for p in LEARNERS))
        click(page, "Back to the club")
        click(page, LEARNERS[0]["name"])
        click(page, LEARNERS[0]["games"][0]["name"])
        click(page, "Say it again")
        page.wait_for_function("document.querySelector('#narrator').currentTime > 0.1")
        assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
        assert not errors, errors
        browser.close()
        print("Passed all 21 activities, retry and replay, focus, and mobile offline narration.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--chromium", help="Path to an installed Chromium executable")
    arguments = parser.parse_args()
    run(arguments.url, arguments.chromium)
