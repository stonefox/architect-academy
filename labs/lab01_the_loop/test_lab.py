import importlib.util
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from fake_claude import (  # noqa: E402
    FakeClaude, final_response, max_tokens_response, reset_ids,
    tool_response, tool_use_block,
)


def _load():
    if os.environ.get("CAA_USE_SOLUTION") == "1":
        name = "solution.py"
    elif os.environ.get("CAA_USE_ORIG") == "1":
        name = "student.orig.py"
    else:
        name = "student.py"
    spec = importlib.util.spec_from_file_location("lab_under_test", os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load()

TOOLS = [
    {"name": "track_parcel", "description": "Look up a parcel by id.",
     "input_schema": {"type": "object", "properties": {"parcel_id": {"type": "string"}},
                      "required": ["parcel_id"]}},
    {"name": "depot_hours", "description": "Opening hours for a depot.",
     "input_schema": {"type": "object", "properties": {"depot": {"type": "string"}},
                      "required": ["depot"]}},
]


def make_impls(log=None):
    log = log if log is not None else []

    def track_parcel(parcel_id):
        log.append(("track_parcel", parcel_id))
        return {"parcel_id": parcel_id, "status": "in transit", "depot": "Hamilton"}

    def depot_hours(depot):
        log.append(("depot_hours", depot))
        return "Open 8am-5pm"

    return {"track_parcel": track_parcel, "depot_hours": depot_hours}


def start():
    return [{"role": "user", "content": "Where is parcel KP100?"}]


class LabCase(unittest.TestCase):
    longMessage = False

    def setUp(self):
        reset_ids()


class TestLoop(LabCase):
    def test_01_stops_on_end_turn(self):
        """Plain answer: one call, then stop on end_turn"""
        client = FakeClaude([final_response("It is in Hamilton.")])
        messages = start()
        result = mod.run_agent(client, TOOLS, messages, make_impls())
        self.assertEqual(client.call_count, 1, "The model said end_turn on the first call, so you should call it exactly once. You called it %d times." % client.call_count)
        self.assertIsNotNone(result, "run_agent should return the final response (the end_turn one).")
        self.assertEqual(result["stop_reason"], "end_turn", "Return the final response dict.")
        self.assertEqual(messages[-1]["role"], "assistant", "Append the assistant reply to messages before returning.")

    def test_02_executes_tool_and_returns_result(self):
        """tool_use -> run the tool -> send ONE tool_result back with the right id"""
        log = []
        block = tool_use_block("track_parcel", {"parcel_id": "KP100"}, block_id="toolu_abc")
        client = FakeClaude([tool_response(block), final_response("In transit.")])
        messages = start()
        mod.run_agent(client, TOOLS, messages, make_impls(log))
        self.assertEqual(log, [("track_parcel", "KP100")], "The track_parcel tool should have run exactly once with parcel_id KP100.")
        self.assertEqual([m["role"] for m in messages], ["user", "assistant", "user", "assistant"], "History should alternate user, assistant, user (tool results), assistant.")
        assistant = messages[1]["content"]
        self.assertTrue(any(b.get("type") == "tool_use" and b.get("id") == "toolu_abc" for b in assistant), "Append the assistant's FULL content list (including the tool_use block), not just its text.")
        results = messages[2]["content"]
        self.assertIsInstance(results, list, "A tool-result message has content that is a LIST of tool_result blocks.")
        self.assertEqual(results[0].get("type"), "tool_result", "Block type must be 'tool_result'.")
        self.assertEqual(results[0].get("tool_use_id"), "toolu_abc", "tool_use_id must match the id of the tool_use block it answers.")
        self.assertIn("in transit", results[0].get("content", ""), "The tool's output should be the content of the tool_result.")

    def test_03_text_next_to_tool_use_does_not_stop_the_loop(self):
        """Trap: text AND tool_use in one response"""
        log = []
        block = tool_use_block("track_parcel", {"parcel_id": "KP100"})
        client = FakeClaude([
            tool_response(block, text="Let me check that for you."),
            final_response("Done."),
        ])
        mod.run_agent(client, TOOLS, start(), make_impls(log))
        self.assertEqual(log, [("track_parcel", "KP100")], "Your loop stopped when the model said 'Let me check that' but stop_reason was tool_use. Check stop_reason, not text.")
        self.assertEqual(client.call_count, 2, "After running the tool you must call the model again so it can use the result.")

    def test_04_parallel_tool_calls_all_answered_in_one_message(self):
        """Three tool_use blocks in one response -> three tool_results in ONE user message"""
        log = []
        b1 = tool_use_block("track_parcel", {"parcel_id": "KP1"}, block_id="toolu_1")
        b2 = tool_use_block("track_parcel", {"parcel_id": "KP2"}, block_id="toolu_2")
        b3 = tool_use_block("depot_hours", {"depot": "Hamilton"}, block_id="toolu_3")
        client = FakeClaude([tool_response(b1, b2, b3), final_response("All three done.")])
        messages = start()
        mod.run_agent(client, TOOLS, messages, make_impls(log))
        self.assertEqual(len(log), 3, "The model asked for 3 tools in one response and you ran %d. Run EVERY tool_use block, not only the first." % len(log))
        user_msgs = [m for m in messages if m["role"] == "user"]
        self.assertEqual(len(user_msgs), 2, "Send ONE user message holding all the tool_results, not one message per tool. Found %d user messages (expected 2: the question and the results)." % len(user_msgs))
        ids = [b.get("tool_use_id") for b in user_msgs[1]["content"]]
        self.assertEqual(ids, ["toolu_1", "toolu_2", "toolu_3"], "Each tool_use needs a tool_result with a matching id, in order. Got ids: %s" % ids)

    def test_05_long_run_is_not_cut_off_by_a_small_cap(self):
        """Trap: 9 tool rounds in a row must still complete"""
        script = [tool_response(tool_use_block("track_parcel", {"parcel_id": "KP%d" % i})) for i in range(9)]
        script.append(final_response("Finally done after many lookups."))
        client = FakeClaude(script)
        log = []
        result = mod.run_agent(client, TOOLS, start(), make_impls(log))
        self.assertEqual(len(log), 9, "All 9 tool rounds should run. An iteration cap is a seatbelt, not the stopping rule: the loop ends when stop_reason is end_turn.")
        self.assertEqual(result["stop_reason"], "end_turn", "Return the final end_turn response.")

    def test_06_tools_sent_on_every_call(self):
        """Trap: forgetting to pass tools after the first call"""
        script = [tool_response(tool_use_block("track_parcel", {"parcel_id": "KP%d" % i})) for i in range(3)]
        script.append(final_response("ok"))
        client = FakeClaude(script)
        mod.run_agent(client, TOOLS, start(), make_impls())
        for i, call in enumerate(client.calls):
            self.assertEqual(call.get("tools"), TOOLS, "Call number %d did not include the tools list. Pass tools=tools on EVERY client.create call." % (i + 1))

    def test_07_model_sees_the_tool_results_next_turn(self):
        """The history you send must contain the tool_result"""
        block = tool_use_block("track_parcel", {"parcel_id": "KP100"}, block_id="toolu_xyz")
        client = FakeClaude([tool_response(block), final_response("ok")])
        mod.run_agent(client, TOOLS, start(), make_impls())
        sent = client.calls[1]["messages"]
        self.assertEqual([m["role"] for m in sent], ["user", "assistant", "user"], "On the second call the model should see: question, its own tool request, then your tool results. You sent roles: %s" % [m["role"] for m in sent])
        self.assertEqual(sent[2]["content"][0].get("tool_use_id"), "toolu_xyz", "The results message must answer toolu_xyz.")

    def test_08_tool_exception_becomes_is_error_result(self):
        """A crashing tool must not crash the agent"""
        def broken(parcel_id):
            raise RuntimeError("depot database offline")
        impls = make_impls()
        impls["track_parcel"] = broken
        block = tool_use_block("track_parcel", {"parcel_id": "KP100"}, block_id="toolu_err")
        client = FakeClaude([tool_response(block), final_response("Sorry, the depot system is down.")])
        messages = start()
        mod.run_agent(client, TOOLS, messages, impls)
        res = messages[2]["content"][0]
        self.assertIs(res.get("is_error"), True, "When a tool raises, set is_error to True on the tool_result so the model knows it failed.")
        self.assertIn("depot database offline", res.get("content", ""), "Put the error message in content so the model can explain or recover.")
        self.assertEqual(client.call_count, 2, "Keep looping after a tool error: the model decides what to do next.")

    def test_09_success_is_not_flagged_as_error(self):
        """Good results must not carry is_error true"""
        block = tool_use_block("track_parcel", {"parcel_id": "KP100"})
        client = FakeClaude([tool_response(block), final_response("ok")])
        messages = start()
        mod.run_agent(client, TOOLS, messages, make_impls())
        self.assertFalse(messages[2]["content"][0].get("is_error"), "A successful tool must not be marked is_error.")

    def test_10_unknown_tool_is_reported_not_crashed(self):
        """The model asks for a tool you do not have"""
        block = tool_use_block("teleport_parcel", {"parcel_id": "KP100"}, block_id="toolu_unk")
        client = FakeClaude([tool_response(block), final_response("I cannot do that.")])
        messages = start()
        mod.run_agent(client, TOOLS, messages, make_impls())
        res = messages[2]["content"][0]
        self.assertEqual(res.get("tool_use_id"), "toolu_unk", "Even an unknown tool needs a tool_result with its id.")
        self.assertIs(res.get("is_error"), True, "Unknown tool: return an is_error tool_result instead of crashing.")

    def test_11_non_string_results_are_serialised(self):
        """Tool returns a dict; content must be a string"""
        block = tool_use_block("track_parcel", {"parcel_id": "KP100"})
        client = FakeClaude([tool_response(block), final_response("ok")])
        messages = start()
        mod.run_agent(client, TOOLS, messages, make_impls())
        content = messages[2]["content"][0]["content"]
        self.assertIsInstance(content, str, "tool_result content should be a string. Use json.dumps for dicts.")
        self.assertEqual(json.loads(content)["status"], "in transit", "Use json.dumps so the model gets valid JSON.")

    def test_12_max_tokens_is_flagged(self):
        """max_tokens means a cut-off answer: raise, do not pretend it is fine"""
        client = FakeClaude([max_tokens_response()])
        with self.assertRaises(mod.MaxTokensError, msg="stop_reason 'max_tokens' means the answer was cut off. Raise MaxTokensError instead of returning it as if complete."):
            mod.run_agent(client, TOOLS, start(), make_impls())

    def test_13_safety_cap_prevents_endless_loops(self):
        """The cap exists only as a seatbelt"""
        script = [tool_response(tool_use_block("track_parcel", {"parcel_id": "KP%d" % i})) for i in range(50)]
        client = FakeClaude(script)
        with self.assertRaises(mod.LoopLimitError, msg="With max_iterations=10 and a model that never finishes, raise LoopLimitError."):
            mod.run_agent(client, TOOLS, start(), make_impls(), max_iterations=10)
        self.assertEqual(client.call_count, 10, "Should have called the model exactly max_iterations (10) times, not %d." % client.call_count)


class TestToolChoice(LabCase):
    def test_14_auto(self):
        """tool_choice auto"""
        req = mod.build_request(start(), TOOLS, "auto")
        self.assertEqual(req.get("tool_choice"), {"type": "auto"}, "'auto' maps to {'type': 'auto'}: the model may answer in plain text.")

    def test_15_any(self):
        """tool_choice any"""
        req = mod.build_request(start(), TOOLS, "any")
        self.assertEqual(req.get("tool_choice"), {"type": "any"}, "'any' maps to {'type': 'any'}: the model must call a tool, its choice which.")

    def test_16_forced_tool(self):
        """tool_choice forced tool"""
        req = mod.build_request(start(), TOOLS, "tool", tool_name="track_parcel")
        self.assertEqual(req.get("tool_choice"), {"type": "tool", "name": "track_parcel"}, "Forcing a specific tool looks like {'type': 'tool', 'name': <tool name>}.")

    def test_17_forced_tool_needs_name(self):
        """Forced tool without a name is a mistake"""
        with self.assertRaises(ValueError, msg="tool_choice='tool' without tool_name should raise ValueError."):
            mod.build_request(start(), TOOLS, "tool")

    def test_18_unknown_choice(self):
        """Unknown tool_choice values are rejected"""
        with self.assertRaises(ValueError, msg="Unknown tool_choice values should raise ValueError."):
            mod.build_request(start(), TOOLS, "banana")

    def test_19_request_has_the_basics(self):
        """Request carries model, max_tokens, tools and messages"""
        msgs = start()
        req = mod.build_request(msgs, TOOLS, "any")
        for key in ("model", "max_tokens", "tools", "messages", "tool_choice"):
            self.assertIn(key, req, "The request dict is missing the key %r." % key)
        self.assertEqual(req["tools"], TOOLS, "tools should be passed through.")
        self.assertEqual(req["messages"], msgs, "messages should be passed through.")


if __name__ == "__main__":
    unittest.main()
