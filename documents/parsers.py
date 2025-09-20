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


def extract_and_chunk(full_text, page_end_positions, chunk_size, overlap_words):
    if not full_text:
        return []

    # Overlap should be at least 0
    overlap_words = max(0, overlap_words)

    # List of words indexes
    words = []
    start_idx = 0
    word_flag = False
    for current_idx, letter in enumerate(full_text):
        if not letter.isspace() and not word_flag:
            # Set the beginning of the word
            start_idx = current_idx
            word_flag = True

        elif letter.isspace() and word_flag:
            # Set the end of the word
            if current_idx > start_idx:
                word = [start_idx, current_idx]
                word_flag = False
                words.append(word)
    
    # Add the last word
    if word_flag and start_idx < len(full_text):
        word = [start_idx, len(full_text)]
        words.append(word)

    chunks = []
    idx_start = 0 # Index of the first word
    i = 0
    while i < len(words):
        # Chunk limit reached with current word
        if(words[i][1] - words[idx_start][0] > chunk_size):
            if i == idx_start:
                # Edge case - add only one word and skip the overlap
                chunks.append([words[i][0], words[i][1]])
                i += 1
                idx_start = i
                continue

            # Add chunk without the current word
            chunks.append([words[idx_start][0], words[i-1][1]])

            count = i - idx_start
            effective_overlap = min(overlap_words, count -1)
            i = idx_start = i - effective_overlap
            continue
        i += 1

    if idx_start < i:
        # Add the last chunk
        chunks.append([words[idx_start][0], words[i-1][1]])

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