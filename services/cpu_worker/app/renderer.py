import fitz


def render_pdf_to_images(pdf_bytes: bytes, dpi: int = 200) -> list[bytes]:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pages = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        matrix = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=matrix)
        img_bytes = pix.tobytes("png")
        pages.append(img_bytes)
    doc.close()
    return pages
