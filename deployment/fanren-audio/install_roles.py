"""Retired role distribution. Do not re-stage an old reader on Windows."""
def stage(config):
    raise RuntimeError("legacy role package retired")


if __name__ == "__main__":
    raise SystemExit("retired; consult original receipts")
