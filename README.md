# CrewAI demo: a crew that ships a feature

A Planner, Coder and Reviewer build a password strength checker in Python. A guardrail
runs the Coder's tests and sends failures back to it, and a router either ships the code
or sends the Reviewer's notes back for another round (at most two).

## Setup (one time)

You need Python 3.10–3.13 and a free Gemini API key from https://aistudio.google.com.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install "crewai[google-genai]" python-dotenv pytest
```

Make a file named `.env` next to `demo.py` with one line (your key, no quotes):

```
GEMINI_API_KEY=your-key-here
```

## Run it

```bash
source .venv/bin/activate     # if you opened a new terminal
python demo.py
pytest output/feature.py -v
```

When it finishes, the code is in `output/feature.py` and the flow diagram opens in your browser.

## What to point out on camera

1. **Agents think out loud**: each agent's reasoning shows up in the boxes.
2. **Context hands off**: the Coder builds on the Planner's spec.
3. **A guardrail fires**: `Guardrail ... blocked ... retrying` means the Coder's tests failed
   (or were missing) and the errors went back to it.
4. **The router branches**: `>>> Reviewer asked for changes` (fix) or `>>> Shipped!` (ship).

## If something goes wrong

- **A Python error at the end**: Gemini returned an error, or the Coder couldn't get its
  tests to pass after several retries. Just run it again.
- **404 / model not found**: change the model name in the `MODEL = ...` line near the top of
  `demo.py` to one listed in AI Studio.
- **429 / rate limit**: you've hit the free quota. Wait a minute, or until the daily reset.
- **401 / unauthenticated**: check the key in `.env`, or make a new one in AI Studio.