"""Lab 1 - The Loop (guide tasks F1.1, F2.3)

Your job: finish the three functions marked TODO. Everything else is given.
Check your work with:   python3 labs/run.py check 1

Vocabulary:
  messages    = the conversation so far (a list of dicts)
  response    = what client.create() gives back (a dict shaped like the real API)
  tool_use    = a block in response["content"] where the model asks for a tool
  tool_result = a block YOU send back with the answer
"""
import json

MODEL = "claude-sonnet-4-5"
MAX_TOKENS = 1024


class MaxTokensError(Exception):
    """The model ran out of room mid-answer."""


class LoopLimitError(Exception):
    """Safety cap reached. A seatbelt, not the way the loop normally ends."""


# ---------------------------------------------------------------------------
# TODO 1 - run ONE tool and package the answer as a tool_result block
# ---------------------------------------------------------------------------
def run_tool(block, tool_impls):
    """block is a tool_use block, e.g.
         {"type": "tool_use", "id": "toolu_01", "name": "track_parcel",
          "input": {"parcel_id": "KP123"}}
    tool_impls maps tool names to Python functions: {"track_parcel": <function>}.

    Return ONE tool_result block:
         {"type": "tool_result", "tool_use_id": <the block's id>,
          "content": <a string>}
    If the tool raised an error (or the name is unknown), still return a
    tool_result, but with "is_error": True and the error message as content.
    """
    # Step a: look up the function:   impl = tool_impls.get(block["name"])
    # Step b: call it with the model's input:   impl(**block["input"])
    # Step c: content must be a STRING. If the result is not a str, use json.dumps(result).
    # Step d: wrap steps a-c in try/except Exception so one broken tool does not crash the agent.
    # HINT: the tool_use_id must match block["id"] exactly, or the API rejects the request.
    raise NotImplementedError("TODO 1: write run_tool")


# ---------------------------------------------------------------------------
# TODO 2 - the agentic loop
# ---------------------------------------------------------------------------
def run_agent(client, tools, messages, tool_impls, max_iterations=25):
    """Keep talking to the model until it says it is done.

    Return the final response (the one with stop_reason "end_turn").
    """
    # Step a: loop (a for-loop up to max_iterations is a fine SAFETY NET; the
    #         real stopping rule is stop_reason).
    # Step b: response = client.create(model=MODEL, max_tokens=MAX_TOKENS,
    #                                  tools=tools, messages=messages)
    #         Pass tools on EVERY call, not just the first.
    # Step c: append the assistant turn to messages, keeping the WHOLE content list:
    #         messages.append({"role": "assistant", "content": response["content"]})
    # Step d: look at response["stop_reason"] (NOT at the text!):
    #           "end_turn"   -> return response
    #           "max_tokens" -> raise MaxTokensError("...")
    #           "tool_use"   -> run EVERY block whose type is "tool_use" using run_tool,
    #                           then append ONE user message holding ALL the results:
    #                           messages.append({"role": "user", "content": [result1, result2, ...]})
    # Step e: if the for-loop runs out, raise LoopLimitError.
    # HINT: the model can put text AND tool_use in one response ("Let me check that"
    #       + a tool call). The text is chatter. stop_reason is the truth.
    raise NotImplementedError("TODO 2: write run_agent")


# ---------------------------------------------------------------------------
# TODO 3 - build a request with a tool_choice setting
# ---------------------------------------------------------------------------
def build_request(messages, tools, tool_choice="auto", tool_name=None):
    """Return the dict you would pass to client.create(**request).

    tool_choice (the parameter) is one of:
      "auto" -> {"type": "auto"}                    model may answer in plain text
      "any"  -> {"type": "any"}                     model MUST call some tool
      "tool" -> {"type": "tool", "name": tool_name} model MUST call that exact tool
    Anything else, or "tool" without a tool_name, raises ValueError.
    """
    # The dict needs these keys: model, max_tokens, tools, messages, tool_choice
    # HINT: the API key is also called "tool_choice", and its value is the small dict above.
    raise NotImplementedError("TODO 3: write build_request")
