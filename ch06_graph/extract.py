"""LLM MENTIONS edges from runbooks and docs.md. Not a scored truth."""
from __future__ import annotations

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.output import NativeOutput
from pydantic_ai.providers.ollama import OllamaProvider

from ch06_graph.build import DOCS, DOCS_MD
from scoreboard.context import pg

NODE_IDS: set[str] = set()


class Mention(BaseModel):
    node: str = Field(description="A node id from the list, exactly")
    why: str = Field(description="The sentence that names it, verbatim")


class Extraction(BaseModel):
    mentions: list[Mention]


def _agent():
    model = OpenAIChatModel(
        "gemma4:12b",
        provider=OllamaProvider(base_url="http://localhost:11434/v1"))
    agent = Agent(model, output_type=NativeOutput(Extraction),
                  retries={"output": 2}, system_prompt=(
        "List every platform node this document is about. Use only ids "
        "from the list. Quote the sentence that names each one."))

    @agent.output_validator
    def known_nodes(out: Extraction) -> Extraction:
        bad = [m.node for m in out.mentions if m.node not in NODE_IDS]
        if bad:
            raise ModelRetry(f"Not in the node list: {bad}")
        return out

    return agent


def extract(doc_id: str, text: str) -> list[tuple]:
    ids = "\n".join(sorted(NODE_IDS))
    out = _agent().run_sync(
        f"Nodes:\n{ids}\n\nDocument:\n{text}").output
    return [(doc_id, "MENTIONS", m.node, "llm", {"why": m.why})
            for m in out.mentions]


def main() -> None:
    global NODE_IDS
    with pg() as conn:
        NODE_IDS = {r[0] for r in conn.execute(
            "SELECT id FROM graph.nodes").fetchall()}
        docs = list((DOCS / "runbooks").glob("*.md"))
        if DOCS_MD.exists():
            docs.append(DOCS_MD)
        n = 0
        for path in docs:
            nid = f"document.{path.stem}"
            rows = extract(nid, path.read_text()[:2000])
            for src, rel, dst, source, attrs in rows:
                conn.execute(
                    "INSERT INTO graph.edges "
                    "(src, relation, dst, source, attrs) "
                    "VALUES (%s, %s, %s, %s, %s::jsonb) "
                    "ON CONFLICT DO NOTHING",
                    (src, rel, dst, source,
                     __import__("json").dumps(attrs)))
                n += 1
                print(f"{src} -{rel}-> {dst}")
        conn.commit()
    print(f"extracted {n} MENTIONS edges")


if __name__ == "__main__":
    main()
