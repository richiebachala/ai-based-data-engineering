"""ch12_ops/emit_span.py: one agent/chat tree to the Collector."""
import time

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

provider = TracerProvider(
    resource=Resource.create({"service.name": "opspulse-agent"}))
provider.add_span_processor(BatchSpanProcessor(
    OTLPSpanExporter(endpoint="http://localhost:4318/v1/traces")))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("opspulse.ch12")

with tracer.start_as_current_span("invoke_agent opspulse-analyst") as agent:
    agent.set_attribute("gen_ai.operation.name", "invoke_agent")
    with tracer.start_as_current_span("chat gemma4:12b") as chat:
        chat.set_attribute("gen_ai.operation.name", "chat")
        chat.set_attribute("gen_ai.provider.name", "ollama")
        chat.set_attribute("gen_ai.request.model", "gemma4:12b")
        chat.set_attribute("gen_ai.usage.input_tokens", 1432)
        chat.set_attribute("gen_ai.usage.output_tokens", 187)
        time.sleep(0.05)

provider.shutdown()
print("trace", format(agent.get_span_context().trace_id, "032x"))
