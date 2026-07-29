"""
Report API route.

GET /api/report/{analysis_id} — returns the generated report.
"""

import json
import logging
import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from backend.models.schemas import ReportResponse, ErrorResponse
from backend.database.models import get_analysis

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/report/{analysis_id}",
    response_model=ReportResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get analysis report",
)
async def get_report(analysis_id: str):
    """Get the generated Markdown/HTML report for an analysis."""
    analysis = await get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    report_data = analysis.get("report")
    if not report_data:
        raise HTTPException(status_code=404, detail="Report not generated yet")

    # Parse report from stored JSON
    report_markdown = _extract_report_markdown(report_data)
    report_html = _markdown_to_html(report_markdown)

    return ReportResponse(
        analysis_id=analysis_id,
        report_markdown=report_markdown,
        report_html=report_html,
    )


def _extract_report_markdown(report_data) -> str:
    """Extract markdown report from various storage formats."""
    if isinstance(report_data, str):
        try:
            parsed = json.loads(report_data)
            if isinstance(parsed, dict):
                return parsed.get("report", parsed.get("content", str(parsed)))
            return str(parsed)
        except json.JSONDecodeError:
            return report_data

    if isinstance(report_data, dict):
        return report_data.get("report", report_data.get("content", json.dumps(report_data, indent=2)))

    return str(report_data)


def _markdown_to_html(markdown_text: str) -> str:
    """
    Basic Markdown to HTML conversion.

    Handles: headers, bold, italic, lists, code blocks, tables, paragraphs.
    For production, consider using a library like markdown2 or mistune.
    """
    html = markdown_text

    # Code blocks (``` ... ```)
    html = re.sub(
        r'```(\w*)\n(.*?)```',
        r'<pre><code class="language-\1">\2</code></pre>',
        html, flags=re.DOTALL
    )

    # Inline code
    html = re.sub(r'`([^`]+)`', r'<code>\1</code>', html)

    # Headers
    html = re.sub(r'^#### (.+)$', r'<h4>\1</h4>', html, flags=re.MULTILINE)
    html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
    html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
    html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)

    # Bold and italic
    html = re.sub(r'\*\*\*(.+?)\*\*\*', r'<strong><em>\1</em></strong>', html)
    html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
    html = re.sub(r'\*(.+?)\*', r'<em>\1</em>', html)

    # Unordered lists
    html = re.sub(r'^[\-\*] (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)

    # Tables (basic)
    lines = html.split('\n')
    in_table = False
    table_html = []
    result_lines = []

    for line in lines:
        if '|' in line and line.strip().startswith('|'):
            if not in_table:
                in_table = True
                table_html = ['<table>']
            cells = [c.strip() for c in line.strip('|').split('|')]
            if all(set(c) <= set('- :') for c in cells):
                continue  # Skip separator row
            row = '<tr>' + ''.join(f'<td>{c}</td>' for c in cells) + '</tr>'
            table_html.append(row)
        else:
            if in_table:
                table_html.append('</table>')
                result_lines.append('\n'.join(table_html))
                table_html = []
                in_table = False
            result_lines.append(line)

    if in_table:
        table_html.append('</table>')
        result_lines.append('\n'.join(table_html))

    html = '\n'.join(result_lines)

    # Wrap consecutive <li> in <ul>
    html = re.sub(r'((?:<li>.*?</li>\n?)+)', r'<ul>\1</ul>', html)

    # Paragraphs (double newlines)
    html = re.sub(r'\n\n+', '</p><p>', html)
    html = f'<p>{html}</p>'

    # Clean up empty paragraphs
    html = re.sub(r'<p>\s*</p>', '', html)

    return html
