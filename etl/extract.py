"""
Data Extraction & Stream Reader Module for NHTSA Datasets
"""

import zipfile
import io
import pandas as pd
from pathlib import Path
from typing import Generator, List, Optional
import config

class NHTSAExtractor:
    """Stream reader for zipped NHTSA flat files without disk decompression overhead."""

    @staticmethod
    def stream_tsv_chunks(
        zip_path: Path,
        internal_filename: str,
        column_names: List[str],
        chunksize: int = config.CHUNK_SIZE,
        max_rows: Optional[int] = None,
        usecols: Optional[List[int]] = None
    ) -> Generator[pd.DataFrame, None, None]:
        """Yields DataFrames in chunks from a tab-separated text file inside a zip."""
        if not zip_path.exists():
            raise FileNotFoundError(f"Zip archive not found: {zip_path}")

        total_yielded = 0
        with zipfile.ZipFile(zip_path, 'r') as zf:
            with zf.open(internal_filename) as f:
                # Wrap in text stream for chunked reading
                reader = pd.read_csv(
                    f,
                    sep='\t',
                    names=column_names,
                    usecols=usecols,
                    chunksize=chunksize,
                    dtype=str,
                    encoding='latin1',
                    on_bad_lines='skip',
                    low_memory=False
                )
                for chunk in reader:
                    if max_rows and total_yielded + len(chunk) > max_rows:
                        slice_len = max_rows - total_yielded
                        if slice_len > 0:
                            yield chunk.iloc[:slice_len]
                        break
                    yield chunk
                    total_yielded += len(chunk)
                    if max_rows and total_yielded >= max_rows:
                        break

    @staticmethod
    def stream_csv_chunks(
        zip_path: Path,
        internal_filename: str,
        chunksize: int = config.CHUNK_SIZE,
        max_rows: Optional[int] = None
    ) -> Generator[pd.DataFrame, None, None]:
        """Yields DataFrames in chunks from a CSV file inside a zip."""
        if not zip_path.exists():
            raise FileNotFoundError(f"Zip archive not found: {zip_path}")

        total_yielded = 0
        with zipfile.ZipFile(zip_path, 'r') as zf:
            with zf.open(internal_filename) as f:
                reader = pd.read_csv(
                    f,
                    chunksize=chunksize,
                    dtype=str,
                    encoding='latin1',
                    on_bad_lines='skip',
                    low_memory=False
                )
                for chunk in reader:
                    if max_rows and total_yielded + len(chunk) > max_rows:
                        slice_len = max_rows - total_yielded
                        if slice_len > 0:
                            yield chunk.iloc[:slice_len]
                        break
                    yield chunk
                    total_yielded += len(chunk)
                    if max_rows and total_yielded >= max_rows:
                        break
