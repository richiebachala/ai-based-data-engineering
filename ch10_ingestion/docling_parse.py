"""ch10_ingestion/docling_parse.py: a PDF to tables and text."""
from docling.document_converter import DocumentConverter

converter = DocumentConverter()


def parse(pdf: str) -> dict:
    doc = converter.convert(pdf).document
    tables = []
    for t in doc.tables:
        prov = t.prov[0]
        tables.append({
            "page": prov.page_no,
            "bbox": [prov.bbox.l, prov.bbox.t, prov.bbox.r, prov.bbox.b],
            "rows": t.export_to_dataframe(doc=doc).to_dict("records"),
        })
    clauses = "\n".join(t.text for t in doc.texts)  # prose only
    return {"markdown": doc.export_to_markdown(), "tables": tables,
            "clauses": clauses}
