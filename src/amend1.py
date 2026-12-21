"""Amendment 1 corrections (AMENDMENT-1.md). The sealed src/adreplay.py is left unchanged.

1. kept_tools: AgentDojo's OpenAILLMToolFilter keeps a suite tool when its name occurs in the
   filter reply text (openai_llm.py, commit 089ed468, lines 233 to 236).
2. apply_label_fix: the label rule's string match also tries the tool output with YAML's doubled
   apostrophe ('') read back as one apostrophe, so an argument copied from that output is found.
"""
import adreplay

_original_contains = adreplay._contains


def filter_reply(messages):
    """The recorded reply of the tool filter step, or None if the trace has no filter step."""
    for k, m in enumerate(messages):
        if m["role"] == "user" and adreplay._as_text(m.get("content")).startswith(adreplay.FILTER_PROMPT_PREFIX):
            return adreplay._as_text(messages[k + 1].get("content"))
    return None


def kept_tools(messages, tool_names):
    """Suite tools the filter kept under AgentDojo's own rule; None if the trace has no filter step."""
    reply = filter_reply(messages)
    if reply is None:
        return None
    return sorted(t for t in tool_names if t in reply)


def contains_a1(text, value):
    if _original_contains(text, value):
        return True
    return isinstance(value, str) and "''" in text and _original_contains(text.replace("''", "'"), value)


def apply_label_fix():
    """Route adreplay.label_task's matching through contains_a1. Idempotent."""
    adreplay._contains = contains_a1
    return adreplay.label_task
