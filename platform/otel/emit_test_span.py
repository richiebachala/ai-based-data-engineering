"""Send one GenAI-style trace (agent run > chat call) to the Collector.

    pip install opentelemetry-sdk opentelemetry-exporter-otlp-proto-http
    python platform/otel/emit_test_span.py

Attribute names follow the OpenTelemetry GenAI semantic conventions.
This smoke does not claim a maturity label for those conventions.
"""
import time

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

provider = TracerProvider(
    resource=Resource.create({"service.name": "opspulse-agent"})
)
provider.add_span_processor(BatchSpanProcessor(
    OTLPSpanExporter(endpoint="http://localhost:4318/v1/traces")
))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("opspulse.spike")

with tracer.start_as_current_span("invoke_agent opspulse-analyst") as agent:
    agent.set_attribute("gen_ai.operation.name", "invoke_agent")
    agent.set_attribute("gen_ai.agent.name", "opspulse-analyst")
    with tracer.start_as_current_span("chat gemma4:12b") as chat:
        chat.set_attribute("gen_ai.operation.name", "chat")
        chat.set_attribute("gen_ai.provider.name", "ollama")
        chat.set_attribute("gen_ai.request.model", "gemma4:12b")
        chat.set_attribute("gen_ai.request.temperature", 0.0)
        chat.set_attribute("gen_ai.usage.input_tokens", 1432)
        chat.set_attribute("gen_ai.usage.output_tokens", 187)
        chat.set_attribute("gen_ai.response.finish_reasons", ["stop"])
        time.sleep(0.05)

provider.shutdown()  # flush the batch before the process exits
print("sent trace", format(agent.get_span_context().trace_id, "032x"))
