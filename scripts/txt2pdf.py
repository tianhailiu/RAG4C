from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4

styles = getSampleStyleSheet()

def txt_to_pdf(txt_file, pdf_file):
    doc = SimpleDocTemplate(pdf_file, pagesize=A4)
    elements = []

    with open(txt_file, "r") as f:
        lines = f.readlines()

    for line in lines:
        line = line.strip()
        if line.startswith("==="):
            title = line.replace("===", "")
            elements.append(Paragraph(f"<b>{title}</b>", styles['Heading1']))
            elements.append(Spacer(1, 12))
        elif line.startswith("System Overview:") or line.startswith("Component Breakdown:") or line.startswith("Relationships and Interfaces:") or line.startswith("Observables Glossary:") or line.startswith("Assumptions, Constraints, and Standards:"):
            elements.append(Paragraph(f"<b>{line}</b>", styles['Heading2']))
            elements.append(Spacer(1, 8))
        elif line.startswith("MRS-REQ") or line.startswith("ERS-REQ") or line.startswith("SRS-REQ"):
            elements.append(Paragraph(f"<b>{line}</b>", styles['Heading3']))
            elements.append(Spacer(1, 1))
        elif line.startswith("**Description"):
            line = line.replace("**", "")
            elements.append(Paragraph(line, styles['Normal']))
            elements.append(Spacer(1, 1))
        elif line.startswith("**Rationale"):
            line = line.replace("**", "")
            elements.append(Paragraph(line, styles['Normal']))
            elements.append(Spacer(1, 1))
        elif line.startswith("**Verification"):
            line = line.replace("**", "")
            elements.append(Paragraph(line, styles['Normal']))
            elements.append(Spacer(1, 6))
        else:
            # treat as normal paragraph (intro, glossary, etc.)
            if line:
                elements.append(Paragraph(line, styles['Normal']))
                elements.append(Spacer(1, 6))

    doc.build(elements)

# Example usage:
txt_to_pdf("../materials/MRS-1000.md", "MRS-1000.pdf")
txt_to_pdf("../materials/ERS-1000.md", "ERS-1000.pdf")
txt_to_pdf("../materials/SRS-1000.md", "SRS-1000.pdf")
