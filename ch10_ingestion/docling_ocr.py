"""ch10_ingestion/docling_ocr.py: a scanned contract through OCR."""
import pypdfium2 as pdfium
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (OcrMacOptions,
                                                PdfPipelineOptions)
from docling.document_converter import DocumentConverter, PdfFormatOption

from ch10_ingestion import docling_parse


def scan(pdf: str, out: str, dpi: int = 200) -> str:
    """An image-only copy of `pdf`, the way a scanner would make it."""
    doc = pdfium.PdfDocument(pdf)
    pages = [doc[i].render(scale=dpi / 72).to_pil().convert("RGB")
             for i in range(len(doc))]
    pages[0].save(out, save_all=True, append_images=pages[1:],
                  resolution=dpi)
    return out


def use_vision_ocr() -> None:
    """Give Listing 10-7 a converter that reads images with macOS Vision."""
    opts = PdfPipelineOptions(ocr_options=OcrMacOptions())
    docling_parse.converter = DocumentConverter(format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
