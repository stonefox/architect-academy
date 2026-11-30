"""Lab 1 - The Loop: reference solution."""
import json

MODEL = "claude-sonnet-4-5"
MAX_TOKENS = 1024


class MaxTokensError(Exception):
    """The model ran out of room mid-answer."""


class LoopLimitError(Exception):
    """Safety cap reached. A seatbelt, not the way the loop normally ends."""


def run_tool(block, tool_impls):
    try:
        impl = tool_impls.get(block["name"])
        if impl is None:
            raise KeyError("No tool named %r is available" % block["name"])
        result = impl(**block["input"])
        content = result if isinstance(result, str) else json.dumps(result)
        return {"type": "tool_result", "tool_use_id": block["id"], "content": content}
    except Exception as exc:
        return {
            "type": "tool_result",
            "tool_use_id": block["id"],
            "content": "Error: %s" % (exc,),
            "is_error": True,
        }


def run_agent(client, tools, messages, tool_impls, max_iterations=25):
    for _ in range(max_iterations):
        response = client.create(
            model=MODEL, max_tokens=MAX_TOKENS, tools=tools, messages=messages
        )
        messages.append({"role": "assistant", "content": response["content"]})
        stop = response["stop_reason"]
        if stop == "end_turn":
            return response
        if stop == "max_tokens":
            raise MaxTokensError("Model hit max_tokens before finishing")
        if stop == "tool_use":
            results = [
                run_tool(b, tool_impls)
                for b in response["content"]
                if b["type"] == "tool_use"
            ]
            messages.append({"role": "user", "content": results})
            continue
        raise ValueError("Unexpected stop_reason: %r" % stop)
    raise LoopLimitError("Safety cap of %d iterations reached" % max_iterations)


def build_request(messages, tools, tool_choice="auto", tool_name=None):
    if tool_choice == "auto":
        choice = {"type": "auto"}
    elif tool_choice == "any":
        choice = {"type": "any"}
    elif tool_choice == "tool":
        if not tool_name:
            raise ValueError("tool_choice 'tool' needs a tool_name")
        choice = {"type": "tool", "name": tool_name}
    else:
        raise ValueError("Unknown tool_choice: %r" % (tool_choice,))
    return {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "tools": tools,
        "messages": messages,
        "tool_choice": choice,
    }
