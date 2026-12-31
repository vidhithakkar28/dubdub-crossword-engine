"""Render technical summary Markdown to one-page PDF (optional reportlab dependency)."""
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate,Paragraph
from reportlab.lib.pagesizes import A4
from pathlib import Path
from xml.sax.saxutils import escape
import re
title=ParagraphStyle('Heading',fontName='Helvetica-Bold',fontSize=18,leading=22,textColor=colors.HexColor('#173355'),spaceAfter=5)
sub=ParagraphStyle('Sub',fontName='Helvetica',fontSize=9.3,leading=12,textColor=colors.HexColor('#45617d'),spaceAfter=14)
body=ParagraphStyle('Main',fontName='Helvetica',fontSize=10,leading=13.7,textColor=colors.HexColor('#162534'),spaceAfter=7)
story=[]
for line in Path('one_page.md').read_text().splitlines():
 if not line.strip():continue
 if line.startswith('# '):story.append(Paragraph(escape(line[2:]),title));continue
 style=sub if line.startswith('Vidhi Thakkar') else body
 t=re.sub(r'\*\*(.*?)\*\*',r'<b>\1</b>',escape(line))
 story.append(Paragraph(t,style))
SimpleDocTemplate('one_page.pdf',pagesize=A4,rightMargin=42,leftMargin=42,topMargin=32,bottomMargin=30).build(story)
