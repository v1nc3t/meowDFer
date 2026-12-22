import os
import re
from .naming_utils import extract_chapter_number, extract_page_number, extract_volume_number

def get_compressed_files(src: str) -> list[str]:
    if not os.path.exists(src):
        raise FileNotFoundError(f"Source directory not found: {src}")

    valid_exts = (
        ".zip", ".cbz", ".rar", ".cbr", ".tar", ".tgz",
        ".gz", ".bz2", ".xz"
    )
    
    files = []
    for f in os.listdir(src):
        full_path = os.path.join(src, f)
        if os.path.isfile(full_path) and f.lower().endswith(valid_exts):
            files.append(f)
    
    if not files:
        raise ValueError(f"No supported compressed files found in directory: {src}")

    return files

def get_folders(src: str) -> list[str]:
    if not os.path.isdir(src):
        raise FileNotFoundError(f"Source directory not found: {src}")

    folders = [f for f in os.listdir(src) if os.path.isdir(os.path.join(src, f))]

    if not folders:
        raise ValueError(f"No folders found in directory: {src}")
    
    return folders

def _split_by_extractor(files: list[str], extractor) -> tuple[list[str], list[tuple[str, Exception]]]:
    valid: list[str] = []
    invalid: list[tuple[str, Exception]] = []
    for f in files:
        try:
            extractor(f)
            valid.append(f)
        except ValueError as e:
            invalid.append((f, e))
    return valid, invalid

def split_valid_chapters(files: list[str]) -> tuple[list[str], list[tuple[str, Exception]]]:
    return _split_by_extractor(files, extract_chapter_number)

def split_valid_volumes(files: list[str]) -> tuple[list[str], list[tuple[str, Exception]]]:
    return _split_by_extractor(files, extract_volume_number)
    
def sort_chapters(files: list[str]) -> list[str]:
    if not files:
        raise ValueError("No folders found to sort.")
    
    for f in files:
        try:
            extract_chapter_number(f)
        except ValueError as e:
            raise ValueError(f"Sorting aborted: Malformed chapter folder structure. Details: {e}")

    return sorted(files, key=extract_chapter_number)

def sort_volumes(files: list[str]) -> list[str]:
    if not files:
        raise ValueError("No folders found to sort.")
    
    return sorted(
        files,
        key=lambda f: (extract_volume_number(f), f)
    )

def get_images(src: str) -> list[str]:
    if not os.path.isdir(src):
        raise FileNotFoundError(f"Source directory not found: {src}")
    
    images = [f for f in os.listdir(src) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]

    if not images:
        raise ValueError(f"No images found in directory: {src}")
    
    return images

def sort_page_number(files: list[str]) -> list[str]:
    if not files:
        raise ValueError("No files found.")

    return sorted(
        files, 
        key=lambda f: (extract_page_number(f), f)
    )

def get_pdfs(src: str) -> list[str]:
    if not os.path.isdir(src):
        raise FileNotFoundError(f"Source directory not found: {src}")
    
    pdfs = [f for f in os.listdir(src) if f.lower().endswith(".pdf")]

    if not pdfs:
        raise ValueError("No PDF files found.")
    
    return pdfs
    
def get_volumes_file(src: str) -> list[int]:
    if not os.path.isfile(src):
        raise FileNotFoundError(f"Volume intervals file not found: {src}")

    with open(src, encoding="utf-8") as f:
        data = "\n".join(line for line in f.read().splitlines() if not line.lstrip().startswith("#"))
    intervals = [int(i) for i in re.split(r"[,\n]", data) if i.strip()]

    if not intervals:
        raise ValueError("Volume intervals must be a non-empty list")
    
    if intervals != sorted(set(intervals)):
        raise ValueError("Volume intervals must be a strictly increasing list")
    
    return intervals

def get_chapter_map(files: list[str]) -> dict[float | int, str]:
    chapter_map: dict[float | int, str] = {}

    for f in files:
        try:
            ch = extract_chapter_number(f)
        except ValueError as e:
            raise ValueError(f"Failed to build chapter map. Extraction error on file '{f}': {e}")

        if ch in chapter_map:
            raise ValueError(
                f"Duplicate chapter detected: {ch}. "
                f"Conflict between current file '{f}' and existing entry '{chapter_map[ch]}'."
            )
        
        chapter_map[ch] = f
    
    return chapter_map