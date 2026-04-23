"""
LLM integration for quotes.

Two public functions:
  - extract_quote_fields(text)           — Part 1a: create a Quote from
    free-form supplier text.
  - extract_quote_patch(current, text)   — Part 2a: apply a natural-language
    edit to an existing Quote, returning ONLY the fields that should change.
"""
import json

from anthropic import Anthropic

MODEL = "claude-sonnet-4-5"

# Tool schema — mirrors Quote model's parseable fields.
# Claude is forced to "call" this tool with arguments matching the schema.
EXTRACT_QUOTE_TOOL = {
    "name": "record_quote",
    "description": (
        "Record a supplier quote extracted from the user's text. "
        "Only include fields you are confident about; leave the rest null."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "supplier_name": {"type": "string", "description": "Name of the supplier/vendor."},
            "product_name": {"type": "string", "description": "The product being quoted."},
            "unit_cost": {"type": ["number", "null"], "description": "Cost per unit in the quoted currency."},
            "shipping_cost": {"type": ["number", "null"], "description": "One-time shipping fee."},
            "sample_cost": {"type": ["number", "null"], "description": "Cost for a sample, if mentioned."},
            "minimum_order_quantity": {"type": ["integer", "null"], "description": "Smallest order the supplier will accept."},
            "production_time": {"type": ["integer", "null"], "description": "Production lead time in days."},
        },
        "required": ["supplier_name", "product_name"],
    },
}

SYSTEM_PROMPT = (
    "You extract structured quote data from free-form supplier messages. "
    "Call the `record_quote` tool with whatever fields you can identify with confidence. "
    "Do not guess. If you can't identify the supplier or the product, do your best — "
    "the user will correct if needed. Return ONLY the tool call, no chat."
)


class ExtractionError(Exception):
    """Raised when the LLM response can't be turned into a valid quote."""


def extract_quote_fields(text: str) -> dict:
    client = Anthropic()
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        tools=[EXTRACT_QUOTE_TOOL],
        tool_choice={"type": "tool", "name": "record_quote"},
        messages=[{"role": "user", "content": text}],
    )

    # Find the tool_use block in the response content.
    for block in response.content:
        if block.type == "tool_use" and block.name == "record_quote":
            return block.input

    raise ExtractionError("Claude did not return a record_quote tool call.")



# ----------------------------------------------------------------------------
# Edit flow (Part 2a): apply a natural-language edit to an existing quote.
# Same tool-use pattern as above, but every field is optional. Claude only
# fills in fields the edit explicitly mentions; everything else stays absent
# and we don't touch those columns.
# ----------------------------------------------------------------------------

APPLY_EDIT_TOOL = {
    "name": "apply_quote_edit",
    "description": (
        "Apply a natural-language edit to a supplier quote. Include ONLY the "
        "fields the user's edit explicitly mentions or clearly implies. Leave "
        "every other field absent — do not repeat the current value."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "supplier_name": {"type": "string"},
            "product_name": {"type": "string"},
            "unit_cost": {"type": ["number", "null"]},
            "shipping_cost": {"type": ["number", "null"]},
            "sample_cost": {"type": ["number", "null"]},
            "minimum_order_quantity": {"type": ["integer", "null"]},
            "production_time": {"type": ["integer", "null"]},
        },
        # No `required` — every field is optional in an edit.
    },
}

EDIT_SYSTEM_PROMPT = (
    "You apply natural-language edits to an existing supplier quote. "
    "You'll be given the current quote state (as JSON) and an edit instruction. "
    "Call `apply_quote_edit` with ONLY the fields that should change. "
    "Do not echo unchanged fields. Do not guess. If the edit is ambiguous, "
    "prefer the narrower interpretation."
)


def extract_quote_patch(current: dict, edit_text: str) -> dict:
    """
    Return a dict of ONLY the fields that should change on the quote,
    based on `edit_text`. Keys are field names matching the Quote model.
    May return an empty dict if Claude decided the edit doesn't map to
    any structured field (rare).
    """
    user_message = (
        f"Current quote state:\n{json.dumps(current, default=str, indent=2)}\n\n"
        f"Edit instruction:\n{edit_text}"
    )

    client = Anthropic()
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=EDIT_SYSTEM_PROMPT,
        tools=[APPLY_EDIT_TOOL],
        tool_choice={"type": "tool", "name": "apply_quote_edit"},
        messages=[{"role": "user", "content": user_message}],
    )

    for block in response.content:
        if block.type == "tool_use" and block.name == "apply_quote_edit":
            return block.input

    raise ExtractionError("Claude did not return an apply_quote_edit tool call.")