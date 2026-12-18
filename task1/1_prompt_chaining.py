# Workflow 1: Prompt Chaining
#
# One big job is split into small steps. The output of one step
# becomes the input of the next one. Between steps we can add a
# plain code check (a "gate") to stop early if something looks wrong.
#
# Real world task: turn messy meeting notes into a follow-up email.
#   step 1 -> pull out the action items
#   gate   -> stop if there are none
#   step 2 -> write the email from those items
#   step 3 -> make the email shorter and friendlier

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
    print("-"*50)
    print(response)
    print("-"*50)
    # the reply is a list of blocks (thinking, text, ...), we only want the text
    return "".join(block.text for block in response.content if block.type == "text")


notes = """
sync w/ design team - tuesday
- homepage banner still blurry on mobile, priya will re-export by thursday
- ravi to send the new pricing table to marketing, no date yet
- we talked about the offsite for a while, nothing decided
- sam needs login bug fixed before the demo on friday
"""

# step 1: get only the action items out of the notes
action_items = llm(
    "List the action items from these meeting notes. "
    "One per line as: owner - task - deadline (write 'no deadline' if missing). "
    "If there are no action items, reply with only the word NONE.\n\n" + notes
)
print("--- action items ---")
print(action_items)

# gate: no point writing an email about nothing
if action_items.strip().upper() == "NONE":
    print("No action items found, nothing to send.")
    raise SystemExit

# step 2: write the email, using the output of step 1
draft = llm(
    "Write a follow-up email to the team that lists these action items "
    "and who owns each one:\n\n" + action_items
)
print("\n--- first draft ---")
print(draft)

# step 3: polish it, using the output of step 2
final_email = llm(
    "Rewrite this email so it is under 100 words and sounds friendly. "
    "Keep every action item, owner and deadline. Reply with only the email.\n\n" + draft
)
print("\n--- final email ---")
print(final_email)
