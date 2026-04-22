"""
LLM integration for quotes.

One public function: `extract_quote_fields(text)` returns a dict of Quote
fields parsed out of free-form supplier text. Raises ExtractionError if
the text doesn't look like a quote (e.g., required fields missing).
"""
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