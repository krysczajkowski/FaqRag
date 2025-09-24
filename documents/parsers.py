from pathlib import Path
from pypdf import PdfReader
import math
import bisect
import re

def pre_clean(text):
    clean_text = re.sub(r"(?<=\w)-\s*(?:\r?\n|\r)\s*(?=\w)", "", text)
    clean_text = re.sub(r"\u00AD", "", clean_text)
    clean_text = re.sub(r"(?:\r\n|\r|\n|\t)+", " ", clean_text)
    clean_text = re.sub(r"\u00A0", " ", clean_text)
    clean_text = re.sub(r"[\u200B-\u200D\uFEFF]", "", clean_text)
    clean_text = re.sub(r"[ ]{2,}", " ", clean_text)
    clean_text = clean_text.strip()
    return clean_text

def extract_text_with_pages(pdf_path:str | Path):
    reader = PdfReader(str(pdf_path))
    result = []
    page_num = 1
    for page in reader.pages:
        raw = page.extract_text() or ""
        clean_text = pre_clean(raw)
        result.append((page_num, (clean_text)))
        page_num += 1
    
    return result

def merge_pages(pdf_path:str | Path):
    texts = []
    for (num, text) in extract_text_with_pages(pdf_path): 
        texts.append(text)

    full_text = " ".join(texts)

    page_end_positions = []
    for text in texts:
        if not page_end_positions:
            page_end_positions.append(len(text))
        else:
            page_end_positions.append(page_end_positions[-1] + len(text) + 1)


    return {'full_text': full_text, 'page_end_positions': page_end_positions}


def extract_and_chunk(pdf_path: str | Path, chunk_size: int = 800, overlap_words: int = 10):
    """
    Splits given pdf into chunks
    pdf_path: path to the pdf
    chunk_size: Number of charactes in a chunk
    overlap_words: Number of WORDS to be overlaped in chunks
    """
    merged_pages = merge_pages(pdf_path)
    full_text = merged_pages['full_text']
    page_end_positions = merged_pages['page_end_positions']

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

    if not words:
        return []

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

        n = len(page_end_positions)
        page_from = bisect.bisect_right(page_end_positions, chunk[0]) + 1
        result['page_from'] = min(max(1, page_from), n)

        page_to = bisect.bisect_left(page_end_positions, chunk[1]) + 1
        result['page_to'] = min(max(1, page_to), n)

        results.append(result)

    return results