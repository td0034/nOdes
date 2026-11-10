"""gzopen.py -- open a capture as text whether it is stored plain or gzipped.

The released repository stores the large captures gzipped; the working tree keeps some of them
plain. Every loader goes through gzopen() so the same script reads either.
"""
import gzip, os


def gzopen(path):
    if path.endswith(".gz"):
        return gzip.open(path, "rt")
    if os.path.exists(path):
        return open(path)
    if os.path.exists(path + ".gz"):
        return gzip.open(path + ".gz", "rt")
    raise FileNotFoundError(2, "No such capture (plain or .gz)", path)
