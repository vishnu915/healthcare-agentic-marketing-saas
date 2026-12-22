import re

def normalize(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n")
    text = re.sub(r"[\t\f\v]+", " ", text)
    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def chunk_text(text: str, max_chars: int = 1100, overlap: int = 140) -> list[str]:
    text = normalize(text)
    if not text: return []
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    buffer = ""
    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if buffer: chunks.append(buffer); buffer = ""
            start = 0
            while start < len(paragraph):
                end = min(start + max_chars, len(paragraph))
                chunks.append(paragraph[start:end].strip())
                if end == len(paragraph): break
                start = max(0, end - overlap)
            continue
        combined = f"{buffer}\n\n{paragraph}" if buffer else paragraph
        if len(combined) > max_chars:
            if buffer: chunks.append(buffer)
            buffer = paragraph
        else:
            buffer = combined
    if buffer: chunks.append(buffer)
    return [chunk for chunk in chunks if chunk]
