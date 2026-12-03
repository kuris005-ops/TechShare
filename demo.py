"""CrewAI demo: a Planner, Coder and Reviewer ship a password strength checker."""
import os, re, subprocess, sys, tempfile
from typing import Literal
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel
from crewai import LLM, Agent, Crew, Process, Task
from crewai.flow.flow import Flow, listen, or_, router, start

load_dotenv()                                   # reads GEMINI_API_KEY from .env
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
MODEL = LLM(model="gemini/gemini-3.5-flash-lite", temperature=0.2)

REQUEST = (
    "Write a Python function check_password(password) that returns a dict with 'score' (0-4), "
    "'label' ('very weak' to 'very strong') and 'tips' (a list of ways to improve it). Check length, "
    "character variety, common passwords like 'password123', and patterns like 'aaaa' or '1234'. "
    "Include pytest tests for clear-cut cases only."
)


def extract_code(text):
    match = re.search(r"```python\n(.*?)```", text, re.S)
    return match.group(1) if match else ""


# Guardrail: actually run the Coder's tests. If they fail, the errors go back to the Coder.
def tests_pass(output):
    code = extract_code(output.raw)
    if "def test_" not in code:
        return (False, "Put the code and its pytest tests in one ```python block.")
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "test_feature.py").write_text(code)
        result = subprocess.run([sys.executable, "-m", "pytest", "-q", tmp], capture_output=True, text=True)
    if result.returncode != 0:
        return (False, "Some tests failed:\n" + result.stdout[-1500:])
    return (True, output.raw)


def build_crew():
    planner = Agent(role="Planner", goal="Turn a feature request into a short spec",
                    backstory="A tech lead who writes clear specs and lists edge cases.", llm=MODEL, verbose=True)
    coder = Agent(role="Coder", goal="Write working Python that meets the spec",
                  backstory="A careful developer who always ships tests.", llm=MODEL, verbose=True)
    reviewer = Agent(role="Reviewer", goal="Approve the code or say exactly what to fix",
                     backstory="A strict senior engineer.", llm=MODEL, verbose=True)

    plan = Task(description="Write a spec for: {request}\nReviewer notes so far: {feedback}",
                expected_output="Function signature, behavior and edge cases.", agent=planner)
    code = Task(description="Implement the spec with pytest tests.",
                expected_output="One ```python block with the function and tests.",
                agent=coder, context=[plan], guardrails=[tests_pass])
    review = Task(description="Review the code against the spec. Start with APPROVED or CHANGES NEEDED.",
                  expected_output="APPROVED or CHANGES NEEDED, then short notes.",
                  agent=reviewer, context=[plan, code])
    return Crew(agents=[planner, coder, reviewer], tasks=[plan, code, review], process=Process.sequential)


class State(BaseModel):
    feedback: str = "None yet."
    code: str = ""
    review: str = ""
    rounds: int = 0


class ShipIt(Flow[State]):
    @start()
    def build(self):
        self.run_crew()

    @router(or_(build, "revise"))
    def check_review(self) -> Literal["ship", "fix"]:
        if self.state.review.startswith("APPROVED") or self.state.rounds >= 2:
            return "ship"
        return "fix"

    @listen("fix")
    def revise(self):
        self.state.rounds += 1
        self.state.feedback = self.state.review
        print(f"\n>>> Reviewer asked for changes. Round {self.state.rounds}...\n")
        self.run_crew()

    @listen("ship")
    def save(self):
        Path("output").mkdir(exist_ok=True)
        Path("output/feature.py").write_text(extract_code(self.state.code))
        print("\n>>> Shipped! Code saved to output/feature.py\n")

    def run_crew(self):
        result = build_crew().kickoff(inputs={"request": REQUEST, "feedback": self.state.feedback})
        _, code, review = result.tasks_output
        self.state.code, self.state.review = code.raw, review.raw.strip()


if __name__ == "__main__":
    flow = ShipIt()
    flow.kickoff()
    flow.plot("flow_diagram.html")