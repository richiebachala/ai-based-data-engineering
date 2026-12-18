"""ch12_ops/wrap_episode.py: fill usage and a trace_id on one episode."""
from opentelemetry import trace


def tokens_from(result) -> tuple[int, int]:
    fn = getattr(result, "usage", None)
    u = fn() if callable(fn) else fn
    if u is None:
        return 0, 0
    prompt = (getattr(u, "input_tokens", 0)
              or getattr(u, "request_tokens", 0) or 0)
    completion = (getattr(u, "output_tokens", 0)
                  or getattr(u, "response_tokens", 0) or 0)
    return int(prompt), int(completion)


def emit(result, model: str) -> str:
    """One invoke_agent + chat span. Returns the hex trace id."""
    tracer = trace.get_tracer("opspulse.ch12")
    prompt, completion = tokens_from(result)
    with tracer.start_as_current_span(
            "invoke_agent opspulse-analyst") as agent:
        agent.set_attribute("gen_ai.operation.name", "invoke_agent")
        with tracer.start_as_current_span(f"chat {model}") as chat:
            chat.set_attribute("gen_ai.operation.name", "chat")
            chat.set_attribute("gen_ai.provider.name", "ollama")
            chat.set_attribute("gen_ai.request.model", model)
            chat.set_attribute("gen_ai.usage.input_tokens", prompt)
            chat.set_attribute("gen_ai.usage.output_tokens",
                               completion)
        ctx = agent.get_span_context()
    return format(ctx.trace_id, "032x")
