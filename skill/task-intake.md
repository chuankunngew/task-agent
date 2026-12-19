---
name: task-intake
description: Use whenever the user asks to add a task. Turn a user's message into a task - resolve the external party, fill in deadline, priority and category, ask for anything missing, then create it.
---

# Task intake

## Required vs Optional

- **Required:** description, category, external party. Never guess these. Ask.
- **Optional:** deadline (defaults to 3 days from now), priority (defaults to medium), status (defaults to pending). Do not ask about these unless the user's wording is ambiguous.

## Workflow

1. Find the external party with `search_external_parties`. Use the exact name it returns.
   - No match: tell the user and ask whether they meant something else. Never invent a party.
   - Several matches: list them and ask which one the user means.
2. Work out the category using the guide below. If two categories fit, name both and ask which one the user means.
3. Resolve relative dates ("Friday", "next week") against today's date from the system prompt.
   If the phrase is ambiguous (e.g. "next Friday"), state the date you understood and ask the user to confirm it.
4. If anything was inferred rather than stated, restate the task in one line and ask for a yes/no before creating it.
   If everything was stated explicitly, create it directly.
5. Call `create_task`. If it returns an error, read the message: fix the input yourself if you can,
   otherwise ask the user for the missing or invalid value.
6. Report back in one line: task id, party, deadline.

## Asking well

- One question per turn. List the options when there are 2-4 plausible answers.
- Say what you already understood, so the user only has to supply the missing part.

## Category guide

- **order:** the party is selling something to us.
- **delivery:** the party is buying or ordering something from us or something needs to be shipped or dispatched.
- **trade-in:** the party is handing in used items for price deduction.

## Priority guide

- **high:** the user says urgent, ASAP, today, or a customer is waiting.
- **low:** the user says whenever, no rush, or when you get a chance.
- **medium:** everything else.
