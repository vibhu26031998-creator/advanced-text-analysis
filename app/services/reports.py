"""
Generates downloadable PDF and DOCX reports from a completed Dataset's
real, persisted analysis results. Nothing here is templated placeholder
text — every figure is read from the database record passed in.
"""
import json
import os
from datetime import datetime

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.config import settings


def _report_dir_for(dataset_id: int) -> str:
    d = os.path.join(settings.report_dir, str(dataset_id))
    os.makedirs(d, exist_ok=True)
    return d


def _keyword_summary(segments) -> list[tuple[str, float]]:
    from collections import defaultdict
    agg = defaultdict(float)
    for seg in segments:
        for kw in seg.keywords:
            agg[kw.keyword] += kw.relevance_score
    return sorted(agg.items(), key=lambda x: x[1], reverse=True)[:15]


def generate_pdf_report(dataset, segments) -> str:
    path = os.path.join(_report_dir_for(dataset.id), f"report_{dataset.id}.pdf")
    doc = SimpleDocTemplate(path, pagesize=letter, topMargin=0.75 * inch, bottomMargin=0.75 * inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleX", parent=styles["Title"], textColor=colors.HexColor("#1f2a44"))
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=colors.HexColor("#1f2a44"), spaceBefore=14)
    body = styles["BodyText"]

    story = [
        Paragraph("Advanced Text Segment Analysis — Report", title_style),
        Paragraph(f"Dataset: {dataset.name}", body),
        Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", body),
        Spacer(1, 16),

        Paragraph("1. Executive Summary", h2),
        Paragraph(
            f"This dataset contains {dataset.total_words} words across {dataset.total_segments} segments "
            f"({dataset.total_tokens} tokens, {dataset.unique_tokens} unique). The overall sentiment is "
            f"<b>{dataset.overall_sentiment}</b> with an average confidence of {dataset.avg_confidence}.",
            body,
        ),

        Paragraph("2. Dataset Information", h2),
        Table(
            [
                ["Source type", dataset.source_type],
                ["Uploaded", dataset.upload_date.strftime("%Y-%m-%d %H:%M UTC") if dataset.upload_date else "-"],
                ["Status", dataset.status.value if hasattr(dataset.status, "value") else str(dataset.status)],
                ["Processing time", f"{dataset.processing_time_seconds}s"],
            ],
            colWidths=[160, 320],
            style=TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d8dee9")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f4f6fb")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]),
        ),

        Paragraph("3. Processing Configuration", h2),
        Paragraph(f"Sentiment method: {dataset.sentiment_method or 'n/a'}", body),
        Paragraph(f"Embedding method: {dataset.embedding_method or 'n/a'}", body),
        Paragraph(f"Topic method: {dataset.topic_method or 'n/a'}", body),

        Paragraph("4. Sentiment Analysis", h2),
        Table(
            [["Positive", "Negative", "Neutral"],
             [f"{dataset.positive_pct}%", f"{dataset.negative_pct}%", f"{dataset.neutral_pct}%"]],
            colWidths=[160, 160, 160],
            style=TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d8dee9")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2a44")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]),
        ),

        Paragraph("5. Top Keywords", h2),
    ]

    kw_summary = _keyword_summary(segments)
    if kw_summary:
        kw_table_data = [["Keyword", "Aggregate Relevance"]] + [
            [k, f"{v:.3f}"] for k, v in kw_summary
        ]
        story.append(Table(
            kw_table_data, colWidths=[300, 180],
            style=TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d8dee9")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2a44")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]),
        ))
    else:
        story.append(Paragraph("No keywords were extracted for this dataset.", body))

    story.append(Paragraph("6. Segment-wise Results", h2))
    seg_data = [["#", "Segment (truncated)", "Sentiment", "Confidence", "Topic"]]
    for seg in segments:
        snippet = (seg.original_text[:70] + "…") if len(seg.original_text) > 70 else seg.original_text
        sent_label = seg.sentiment.label if seg.sentiment else "-"
        sent_conf = f"{seg.sentiment.confidence:.2f}" if seg.sentiment else "-"
        topic_label = seg.topics[0].topic_label if seg.topics else "-"
        seg_data.append([str(seg.segment_index + 1), snippet, sent_label, sent_conf, topic_label])

    story.append(Table(
        seg_data, colWidths=[25, 250, 65, 65, 95],
        style=TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d8dee9")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2a44")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ]),
    ))

    story.append(Paragraph("7. Conclusions", h2))
    story.append(Paragraph(
        f"Analysis of this dataset identified {len(set(t.topic_index for s in segments for t in s.topics)) or 0} "
        f"distinct topic(s) and an overall '{dataset.overall_sentiment}' sentiment profile. "
        "Segment-level detail, keyword relevance, and topic assignments above were computed directly from the "
        "supplied text using the configured NLP pipeline.",
        body,
    ))

    doc.build(story)
    return path


def generate_docx_report(dataset, segments) -> str:
    path = os.path.join(_report_dir_for(dataset.id), f"report_{dataset.id}.docx")
    doc = Document()

    title = doc.add_heading("Advanced Text Segment Analysis — Report", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph(f"Dataset: {dataset.name}")
    doc.add_paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")

    doc.add_heading("1. Executive Summary", level=1)
    doc.add_paragraph(
        f"This dataset contains {dataset.total_words} words across {dataset.total_segments} segments "
        f"({dataset.total_tokens} tokens, {dataset.unique_tokens} unique). Overall sentiment: "
        f"{dataset.overall_sentiment} (avg. confidence {dataset.avg_confidence})."
    )

    doc.add_heading("2. Dataset Information", level=1)
    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for k, v in [
        ("Source type", dataset.source_type),
        ("Uploaded", dataset.upload_date.strftime("%Y-%m-%d %H:%M UTC") if dataset.upload_date else "-"),
        ("Status", dataset.status.value if hasattr(dataset.status, "value") else str(dataset.status)),
        ("Processing time", f"{dataset.processing_time_seconds}s"),
    ]:
        row = table.add_row().cells
        row[0].text, row[1].text = k, str(v)

    doc.add_heading("3. Processing Configuration", level=1)
    doc.add_paragraph(f"Sentiment method: {dataset.sentiment_method or 'n/a'}")
    doc.add_paragraph(f"Embedding method: {dataset.embedding_method or 'n/a'}")
    doc.add_paragraph(f"Topic method: {dataset.topic_method or 'n/a'}")

    doc.add_heading("4. Sentiment Analysis", level=1)
    doc.add_paragraph(
        f"Positive: {dataset.positive_pct}%   Negative: {dataset.negative_pct}%   Neutral: {dataset.neutral_pct}%"
    )

    doc.add_heading("5. Top Keywords", level=1)
    kw_summary = _keyword_summary(segments)
    if kw_summary:
        kw_table = doc.add_table(rows=1, cols=2)
        kw_table.style = "Table Grid"
        hdr = kw_table.rows[0].cells
        hdr[0].text, hdr[1].text = "Keyword", "Aggregate Relevance"
        for k, v in kw_summary:
            row = kw_table.add_row().cells
            row[0].text, row[1].text = k, f"{v:.3f}"
    else:
        doc.add_paragraph("No keywords were extracted for this dataset.")

    doc.add_heading("6. Segment-wise Results", level=1)
    seg_table = doc.add_table(rows=1, cols=5)
    seg_table.style = "Table Grid"
    hdr = seg_table.rows[0].cells
    for i, h in enumerate(["#", "Segment", "Sentiment", "Confidence", "Topic"]):
        hdr[i].text = h
    for seg in segments:
        row = seg_table.add_row().cells
        row[0].text = str(seg.segment_index + 1)
        row[1].text = seg.original_text[:120]
        row[2].text = seg.sentiment.label if seg.sentiment else "-"
        row[3].text = f"{seg.sentiment.confidence:.2f}" if seg.sentiment else "-"
        row[4].text = seg.topics[0].topic_label if seg.topics else "-"

    doc.add_heading("7. Conclusions", level=1)
    doc.add_paragraph(
        "Segment-level detail, keyword relevance, and topic assignments above were computed directly "
        "from the supplied text using the configured NLP pipeline."
    )

    doc.save(path)
    return path
