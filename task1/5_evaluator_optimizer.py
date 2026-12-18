# Workflow 5: Evaluator-Optimizer
#
# One call writes something, a second call judges it against clear rules.
# If it fails, the feedback goes back to the writer and it tries again.
# The loop ends when the evaluator is happy or we run out of tries.
#
# Real world task: write a product description for an online shop.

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


product = "Steel water bottle, 650 ml, keeps drinks cold for 12 hours, leak proof lid, fits car cup holders."

# the rules the evaluator checks. the writer sees them too.
rules = """
1. Under 50 words.
2. Mentions the 750 ml size and the 24 hour cooling.
3. No exaggerated claims like "best in the world".
4. Ends with a short call to action.
"""

MAX_TRIES = 3
feedback = ""
description = ""

for attempt in range(1, MAX_TRIES + 1):
    # generator: write it (or rewrite it using the last feedback)
    prompt = "Write a product description.\n\nProduct: " + product + "\n\nRules:" + rules
    if feedback:
        prompt += (
            "\nYour previous attempt:\n" + description +
            "\n\nIt was rejected for this reason:\n" + feedback +
            "\n\nWrite an improved version."
        )
    prompt += "\nReply with only the description."
    print("-"*100)
    print("Prompt:", prompt)
    print("-"*100)
    description = llm(prompt)
    print("\n--- attempt", attempt, "---")
    print(description)

    # evaluator: a separate call that only judges, it does not rewrite
    verdict = llm(
        "Check this product description against the rules.\n\n"
        "Rules:" + rules + "\nDescription:\n" + description + "\n\n"
        "First line of your reply must be PASS or FAIL. "
        "If FAIL, say on the next lines which rules are broken and how to fix them."
    )
    print("evaluator:", verdict)

    if verdict.strip().upper().startswith("PASS"):
        print("\nAccepted after", attempt, "attempt(s).")
        break

    # keep the feedback for the next round
    feedback = verdict
else:
    # the loop finished without a PASS
    print("\nStill failing after", MAX_TRIES, "tries, using the last version.")
