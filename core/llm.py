
import os

from types import SimpleNamespace
from dotenv import load_dotenv

from openai import (
    OpenAI,
    APIConnectionError,
    APIStatusError
)

load_dotenv()

def get_provider():

    provider = os.getenv(
        "LLM_PROVIDER", "groq"
    ).lower()

    if provider not in {"groq", "ollama"}:
        raise ValueError("Invalid LLM provider")

    return provider

def get_model(provider=None):

    provider = provider or get_provider()

    if provider == "groq":

        return os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-20b"
        )

    return os.getenv(
        "OLLAMA_MODEL",
        "llama3.1:8b"
    )

def fallback_enabled():

    return os.getenv(
        "LLM_FALLBACK_ENABLED",
        "true"
    ).lower() == "true"

def create_provider_client(provider):

    if provider == "groq":

        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY is missing in .env"
            )

        return OpenAI(
            api_key=api_key,
            base_url=os.getenv(
                "GROQ_BASE_URL",
                "https://api.groq.com/openai/v1"
            ),
            timeout=60.0,
            max_retries=0
        )

    if provider == "ollama":

        return OpenAI(
            api_key="ollama",
            base_url=os.getenv(
                "OLLAMA_BASE_URL",
                "http://127.0.0.1:11434/v1"
            ),
            timeout=300.0,
            max_retries=0
        )

    raise ValueError("Unsupported provider")

class ProviderSession:

    def __init__(self):

        self.provider = get_provider()

        self.client = create_provider_client(
            self.provider
        )

    def switch_to_ollama(self):

        self.client = create_provider_client(
            "ollama"
        )

        self.provider = "ollama"

def get_client():

    return ProviderSession()

def convert_tools(tools):

    converted = []

    for tool in tools:

        converted.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["parameters"]
            }
        })

    return converted

def convert_messages(instructions, inputs):

    messages = [{
        "role": "system",
        "content": instructions
    }]

    pending_calls = []

    def flush_calls():

        if pending_calls:

            messages.append({
                "role": "assistant",
                "content": None,
                "tool_calls": pending_calls.copy()
            })

            pending_calls.clear()

    for item in inputs:

        if isinstance(item, dict):

            flush_calls()

            if item.get("type") == "function_call_output":

                messages.append({
                    "role": "tool",
                    "tool_call_id": item["call_id"],
                    "content": item["output"]
                })

            elif "role" in item:

                messages.append({
                    "role": item["role"],
                    "content": item["content"]
                })

        elif getattr(item, "type", None) == "function_call":

            pending_calls.append({
                "id": item.call_id,
                "type": "function",
                "function": {
                    "name": item.name,
                    "arguments": item.arguments
                }
            })

    flush_calls()

    return messages

def call_model(session, instructions, inputs, tools):

    messages = convert_messages(
        instructions,
        inputs
    )

    parameters = {
        "model": get_model(session.provider),
        "messages": messages
    }

    if session.provider == "groq":

        parameters["max_completion_tokens"] = 3000

    else:

        parameters["max_tokens"] = 3000

    if tools:

        parameters["tools"] = convert_tools(tools)
        parameters["tool_choice"] = "auto"

    response = session.client.chat.completions.create(
        **parameters
    )

    message = response.choices[0].message

    output = []

    for call in message.tool_calls or []:

        output.append(
            SimpleNamespace(
                type="function_call",
                name=call.function.name,
                arguments=call.function.arguments,
                call_id=call.id
            )
        )

    raw_usage = response.usage

    usage = SimpleNamespace(
        input_tokens=getattr(
            raw_usage, "prompt_tokens", None
        ),
        output_tokens=getattr(
            raw_usage, "completion_tokens", None
        )
    )

    return SimpleNamespace(
        output=output,
        output_text=message.content or "",
        usage=usage,
        provider=session.provider,
        model=get_model(session.provider)
    )


def is_recoverable(error):

    if isinstance(error, APIConnectionError):
        return True

    if isinstance(error, APIStatusError):

        status = error.status_code

        if status in {408, 429} or status >= 500:
            return True

        if status == 400:

            body = getattr(error, "body", None)

            if not isinstance(body, dict):
                body = {}

            details = body.get("error", body)

            if not isinstance(details, dict):
                details = {}

            code = (
                details.get("code")
                or getattr(error, "code", "")
                or ""
            )

            if code in {
                "tool_use_failed",
                "tool_call_validation_failed"
            }:
                return True

            if details.get("failed_generation"):
                return True

    return False


def generate_response(
    client,
    instructions,
    inputs,
    tools
):

    try:

        return call_model(
            client,
            instructions,
            inputs,
            tools
        )

    except (APIConnectionError, APIStatusError) as error:

        if (
            client.provider == "groq"
            and fallback_enabled()
            and is_recoverable(error)
        ):

            print(
                "[Fallback] Groq unavailable:",
                type(error).__name__
            )

            print(
                "[Fallback] Switching to Ollama"
            )

            client.switch_to_ollama()

            return call_model(
                client,
                instructions,
                inputs,
                tools
            )

        raise

if __name__ == "__main__":

    client = get_client()

    print("Configured provider:", client.provider)
    print("Configured model:", get_model(client.provider))

    response = generate_response(
        client,
        "You are a helpful assistant.",
        [{
            "role": "user",
            "content": (
                "Reply with exactly: "
                "ResolveAI connection successful."
            )
        }],
        []
    )

    print("Actual provider:", response.provider)
    print("Actual model:", response.model)
    print("Response:", response.output_text)