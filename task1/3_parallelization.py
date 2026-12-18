# Workflow 3: Parallelization
#
# Several LLM calls run at the same time and we combine the results
# in code. Two common flavours:
#   sectioning -> split the job into independent parts (used here)
#   voting     -> run the same prompt a few times and compare answers
#
# Real world task: review a piece of code.
# Three reviewers look at it at once, each caring about one thing only:
# security, performance, readability.

from concurrent.futures import ThreadPoolExecutor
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


code = '''
def get_user_orders(db, user_id):
    users = db.execute("SELECT * FROM users").fetchall()
    for u in users:
        if u[0] == user_id:
            q = "SELECT * FROM orders WHERE user_id = " + str(user_id)
            return db.execute(q).fetchall()
'''

# each reviewer gets the same code but a different focus
focuses = {
    "security": "Look only for security problems.",
    "performance": "Look only for performance problems.",
    "readability": "Look only at naming, structure and readability.",
}


def review(focus):
    return llm(
        "You are reviewing code. " + focuses[focus] + " "
        "Give at most 3 short bullet points. If you find nothing, say so.\n\n" + code
    )


# run the three reviews at the same time instead of one after another.
# the calls are just waiting on the network, so threads are enough.
with ThreadPoolExecutor() as pool:
    results = list(pool.map(review, focuses))

# combine the results in plain code, no extra LLM call needed
for focus, result in zip(focuses, results):
    print("\n===", focus.upper(), "===")
    print(result)
