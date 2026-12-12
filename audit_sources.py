import zipfile
import glob
import os
import time

def audit_sources():
    print("=== SOURCE DATASET AUDIT (INDEPENDENT VERIFICATION) ===", flush=True)
    zip_files = sorted(glob.glob("*.zip"))
    
    total_source_lines = 0
    for zf_path in zip_files:
        t0 = time.time()
        try:
            with zipfile.ZipFile(zf_path, 'r') as z:
                for info in z.infolist():
                    size_mb = info.file_size / (1024 * 1024)
                    compressed_mb = info.compress_size / (1024 * 1024)
                    
                    # Fast byte block counting
                    lines = 0
                    sample_header = None
                    with z.open(info.filename, 'r') as f:
                        # read first line to check header / delimiter
                        first_line = f.readline()
                        if first_line:
                            lines += 1
                            sample_header = first_line.decode('latin1', errors='replace')
                        while True:
                            chunk = f.read(1024 * 1024 * 4) # 4MB buffer
                            if not chunk:
                                break
                            lines += chunk.count(b'\n')
                    
                    elapsed = time.time() - t0
                    print(f"Archive: {zf_path:<32} File: {info.filename:<26} Size: {size_mb:>8.2f} MB  Lines: {lines:>10,}  ({elapsed:.2f}s)", flush=True)
                    if sample_header:
                        col_count = len(sample_header.split('\t')) if '\t' in sample_header else len(sample_header.split(','))
                        delim = 'TAB' if '\t' in sample_header else 'COMMA'
                        print(f"    Delimiter: {delim}, Sample Columns: {col_count}, First 80 chars: {sample_header[:80].strip()}", flush=True)
        except Exception as e:
            print(f"Error reading {zf_path}: {e}", flush=True)

if __name__ == '__main__':
    audit_sources()
