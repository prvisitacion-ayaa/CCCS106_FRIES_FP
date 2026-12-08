from pathlib import Path
import re

code = Path("src/data/repository.py").read_text(encoding="utf-8")

code = code.replace('f"INSERT OR REPLACE', "")

pattern = r"""execute\(\s*f["']"""
matches = list(re.finditer(pattern, code))

print("Matches:", len(matches))

for match in matches:
    line = code.count("\n", 0, match.start()) + 1
    print(f"\nLine: {line}")
    print(code[match.start() - 100:match.start() + 180])
    print("---")

print("Contains %s:", "%s" in code)
print("Contains .format(:", ".format(" in code)