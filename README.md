# Little Learning Club

Little Learning Club is a CAST Minds instructional design prototype for early learning. It provides 21 picture-based activities across three learner profiles, with spoken directions and feedback. The prototype explores how activity choice, formative feedback, and brief opportunities to explain a response can support learner agency and reasoning.

## Run the prototype

Requires Python 3.10 or later and a browser with JavaScript. From the repository root, run:

```bash
python3 app.py
```

Open [http://localhost:3000](http://localhost:3000). Use `--port 3001` to select a different port. The built-in server is intended for local development and demonstrations.

## Facilitate a session

1. Open **Facilitator guide** from the home screen. Review the objective and observation prompt for the intended activity.
2. Let the learner select an activity and decide when to repeat, pause, or stop. Provide time to respond before replaying the directions or modeling an example.
3. Observe the strategy in addition to the answer. Invite the learner to explain a choice through speech, pointing, or gesture. Use a new example to check whether the learner can apply the skill independently.

The guide supports formative observation. The app does not record responses or calculate learner scores.

## Instructional engineering notes

Write the objective as an observable action. In **Count It**, ask the learner to touch each apple once, then give the total. In **What Comes Next?**, ask the learner to show where the pattern repeats before predicting the next item. A correct selection alone gives limited evidence about the strategy used.

Use a round-specific hint when the activity calls for a particular strategy. A retry preserves all choices and gives the learner another opportunity to act. Exploration activities accept every selection and can be repeated in any order. Keep facilitator observations outside the game state so a session can restart without carrying forward a judgment about the learner.

During content review, verify the spoken prompt, picture, answer key, and feedback together. After revising an activity, check that its observation prompt still describes behavior a facilitator can see or hear.

## Implementation

| Component | Responsibility |
| --- | --- |
| `content.json` and `club_content.py` | Define the activity catalog and validate answer indices, facilitator notes, and narration references at startup. |
| `game.py` | Render the facilitator guide and resolve quiz and exploration interactions. |
| `app.py` | Serve Python-generated views and their matching offline snapshot. |
| `browser.js` and `sw.js` | Manage keyboard focus, narration, and offline access. |

Python renders the small set of supported activity states at startup. The browser uses the same views online and offline. The facilitator guide and narration are available offline after the first successful online load over HTTPS or localhost.

## Maintenance and release procedure

1. Update the activity objective and observation prompt when changing an activity. Answer indices start at zero. A picture token such as `🌙|Moon` provides an accessible label. If spoken wording changes, update its narration entry and MP3.
2. Restart the server and run `python3 -m unittest discover -s tests -v`. Review reported failures before publishing. GitHub Actions runs the Python suite on 3.10 and 3.12.
3. Verify keyboard navigation, quiz feedback, and narration in the browser. After the service worker activates, switch the browser offline, reload, then open an activity and the facilitator guide.
4. Review the personalized names and bundled narration before changing repository visibility or distributing the prototype outside its intended audience.
