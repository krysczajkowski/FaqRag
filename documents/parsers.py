from pathlib import Path
from pypdf import PdfReader
import math

def extract_text_with_pages(pdf_path:str | Path):
    """
    wejście: ścieżka do pliku PDF,
    wyjście: lista krotek (numer_strony, tekst).
    """
    reader = PdfReader(str(pdf_path))
    result = []
    page_num = 1
    for page in reader.pages:
        result.append((page_num, (page.extract_text() or "").strip()))
        page_num += 1
    
    return result

def merge_pages(pdf_path:str | Path):
    texts = []
    for (num, text) in extract_text_with_pages(pdf_path): 
        text = text.strip()
        texts.append(text)

    full_text = " ".join(texts)

    page_end_positions = []
    for text in texts:
        if not page_end_positions:
            page_end_positions.append(len(text))
        else:
            page_end_positions.append(page_end_positions[-1] + len(text) + 1)


    return {'full_text': full_text, 'page_end_positions': page_end_positions}


def extract_and_chunk(full_text, page_end_positions, chunk_size):
    if not full_text:
        return []

    words = []
    start_idx = 0
    word_flag = False
    for current_idx, letter in enumerate(full_text):
        if not letter.isspace() and not word_flag:
            # Ustawiamy początek słowa
            start_idx = current_idx
            word_flag = True

        elif letter.isspace() and word_flag:
            # Ustawiamy koniec słowa
            if current_idx > start_idx:
                word = [start_idx, current_idx]
                word_flag = False
                words.append(word)
    
    # Dodaje ostatnie słowo
    if word_flag and start_idx < len(full_text):
        word = [start_idx, len(full_text)]
        words.append(word)

    # Stwórz chunki z całych słow
    chunks = []
    chunk = []

    # Tworze chunki lekko wieksze niz chunk_size
    for iteration, word in enumerate(words):
        chunk.append(word)

        if (chunk[-1][1] - chunk[0][0] >= chunk_size) or iteration == len(words)-1:
            chunks.append([chunk[0][0], chunk[-1][1]]) # [start, end_exclusive]
            chunk = []

    results = []
    for chunk in chunks:
        result = {}
        result['text'] = full_text[chunk[0]:chunk[1]]

        # Set default values 
        result['page_from'] = 1
        result['page_to'] = len(page_end_positions)

        for position_idx, position in enumerate(page_end_positions):
            if chunk[0] < position:
                result['page_from'] = position_idx + 1 # Pages should start from 1, not 0
                break

        for position_idx, position in enumerate(page_end_positions):
            if chunk[1] <= position:
                result['page_to'] = position_idx + 1 # Pages should start from 1, not 0
                break

        results.append(result)

    return results
