"""Copy the PUBLIC-source KBs from the git-ignored master into the safe folder.

Only folders built from public pages are copied (macro, Shopee seller education,
TikTok Shop seller academy). The internal content KB and the real top line are
never copied: kb-deck-devil-synthetic/ has its own synthetic versions.
Personal names are removed; binaries (xlsx/pdf) are not copied.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "kb-deck-devil"
SAFE = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "kb-deck-devil-synthetic"
PUBLIC_FOLDERS = ("macro-kb", "shopee-kb", "competitor-tiktok-kb")
TEXT_SUFFIXES = {".md", ".csv"}
SCRUB = [
    (re.compile(r"reviewed by Kevin", re.I), "reviewed by the KB team"),
    (re.compile(r"with Kevin's (approval|permission)", re.I), r"with the team's \1"),
    (re.compile(r"Kevin's (approval|permission)", re.I), r"the team's \1"),
    (re.compile(r"\bKevin\b"), "the KB team"),
]


def main():
    for folder in PUBLIC_FOLDERS:
        src_dir, dst_dir = MASTER / folder, SAFE / folder
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        copied = 0
        for src in sorted(src_dir.rglob("*")):
            if not src.is_file() or src.suffix.lower() not in TEXT_SUFFIXES:
                continue
            text = src.read_text(encoding="utf-8-sig")
            for pattern, repl in SCRUB:
                text = pattern.sub(repl, text)
            dst = dst_dir / src.relative_to(src_dir)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(text, encoding="utf-8", newline="")
            copied += 1
        print(f"{folder}: {copied} files")


if __name__ == "__main__":
    main()
