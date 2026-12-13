
import json

from core.llm import (
    get_client,
    generate_response
)

from sandbox.seed import (
    seed_database,
    get_settled_total
)

seed_database()

client = get_client()

tools = [
    {
        "type": "function",
        "name": "get_collection_total",
        "description": (
            "Retrieve the actual settled collection "
            "total from the business database."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False
        }
    }
]

inputs = [{
    "role": "user",
    "content": (
        "What is the actual settled collection total? "
        "Use the available tool to retrieve it."
    )
}]

instructions = (
    "Use the provided tool to retrieve the answer. "
    "Never invent a collection amount. "
    "After receiving the result, report it."
)

response = generate_response(
    client,
    instructions,
    inputs,
    tools
)

assert response.output, "Model did not select a tool"

inputs.extend(response.output)

for call in response.output:

    assert call.name == "get_collection_total"
    assert json.loads(call.arguments) == {}

    print("Selected tool:", call.name)
    print("Arguments:", call.arguments)

    total = get_settled_total()

    result = {
        "total": total,
        "currency": "INR"
    }

    print("Actual database result:", result)

    inputs.append({
        "type": "function_call_output",
        "call_id": call.call_id,
        "output": json.dumps(result)
    })

final_response = generate_response(
    client,
    instructions,
    inputs,
    []
)

print("\nProvider:", final_response.provider)
print("Final answer:", final_response.output_text)

assert str(total) in final_response.output_text.replace(",", "")

print("\nTool calling test PASSED")