# Workflow 2: Routing
#
# First call looks at the input and decides what kind it is.
# Then we send it to the prompt that is built for that kind.
# Each route can have its own instructions, so none of them
# has to be good at everything.
#
# Real world task: answer a customer support ticket.
#   router -> billing / technical / general
#   then the matching specialist prompt writes the reply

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


# one specialist prompt per route
routes = {
    "billing": "You are a billing support agent. Be precise about money and dates. "
               "If a refund is involved, explain the steps and how long it takes.",
    "technical": "You are a technical support agent. Give numbered troubleshooting "
                 "steps, starting with the simplest thing to try.",
    "general": "You are a friendly support agent. Answer briefly and clearly.",
}


def route(ticket):
    """Ask the model which route this ticket belongs to."""
    answer = llm(
        "Classify this support ticket as one of: billing, technical, general. "
        "Reply with only that one word.\n\nTicket: " + ticket
    )
    category = answer.strip().lower()
    # if the model says something unexpected, fall back to the general route
    if category not in routes:
        category = "general"
    return category


def handle(ticket):
    category = route(ticket)
    print("routed to:", category)
    return llm(routes[category] + "\n\nReply to this customer ticket:\n" + ticket)


tickets = [
    "I was charged twice for my subscription this month. Can I get one refunded?",
    "The app crashes every time I try to upload a photo from my phone.",
    "Do you have a student discount?",
]

for ticket in tickets:
    print("\nTICKET:", ticket)
    print(handle(ticket))
