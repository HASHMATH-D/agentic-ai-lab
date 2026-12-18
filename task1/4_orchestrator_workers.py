# Workflow 4: Orchestrator-Workers
#
# An orchestrator call reads the task and decides what the subtasks are.
# Worker calls do one subtask each. A final call puts the pieces together.
#
# It looks like parallelization, but there the subtasks are written by us
# in the code. Here the model picks them, so they change with the input.
#
# Real world task: plan a weekend trip.

from pathlib import Path

import anthropic
from dotenv import load_dotenv

# read ANTHROPIC_API_KEY from the .env file sitting next to this script
load_dotenv(Path(__file__).parent / ".env")

client = anthropic.Anthropic()  # uses the key we just loaded
MODEL = "claude-haiku-5-5"


def llm(prompt):
    """Send one prompt to Claude and return the text of the reply."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=16000,
        messages=[{"role": "user", "content": prompt}],
    )
    # the reply is a list of blocks (thinking, text, ...), we only want the text
    return "".join(block.text for block in response.content if block.type == "text")


task = "Plan a 2 day trip to Jaipur for two people on a budget of 15000 rupees."

# orchestrator: break the task into subtasks. we do not tell it which ones.
plan = llm(
    "Break this task into 3 to 5 independent subtasks that different people "
    "could work on separately. Reply with one subtask per line and nothing else, "
    "no numbering.\n\nTask: " + task
)
subtasks = [line.strip() for line in plan.splitlines() if line.strip()]

print("--- subtasks picked by the orchestrator ---")
for subtask in subtasks:
    print("-", subtask)

# workers: one call per subtask. each worker also sees the overall task
# so its answer fits the bigger picture.
worker_results = []
for subtask in subtasks:
    result = llm(
        "Overall task: " + task + "\n\n"
        "Your part: " + subtask + "\n\n"
        "Do only your part. Keep it under 120 words."
    )
    worker_results.append("## " + subtask + "\n" + result)
    print("\ndone:", subtask)

# synthesis: merge all the worker outputs into one answer
final_plan = llm(
    "Combine these pieces into one clear trip plan. Fix anything that "
    "conflicts and check the total stays inside the budget.\n\n"
    "Task: " + task + "\n\n" + "\n\n".join(worker_results)
)
print("\n--- final plan ---")
print(final_plan)
