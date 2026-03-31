import fitz  # PyMuPDF

def extract_text_from_pdf(filepath: str) -> str:
    """
    Extract text content from a PDF document.
    """
    try:
        doc = fitz.open(filepath)
        text_content = []
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text_content.append(page.get_text())
        
        doc.close()
        return "\n".join(text_content)
    except Exception as e:
        print(f"Error parsing PDF {filepath}: {e}")
        return ""
