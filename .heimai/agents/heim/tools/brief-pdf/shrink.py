import sys, fitz
# Every page drawn as a JPEG and put in a new PDF: small enough to mail, the text no longer selectable.
src, dst, zoom, q = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
doc = fitz.open(src)
out = fitz.open()
for page in doc:
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    img = pix.tobytes("jpeg", jpg_quality=q)
    p = out.new_page(width=page.rect.width, height=page.rect.height)
    p.insert_image(p.rect, stream=img)
out.save(dst, deflate=True)
print(dst, len(doc), "pages")
