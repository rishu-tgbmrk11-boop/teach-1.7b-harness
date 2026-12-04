"""Count AGENTS.md tokens exactly as the Portal does. Limit: 3000.

    python count_tokens.py AGENTS.md
"""

import sys

from tokenizers import Tokenizer

LIMIT = 3000

text = open(sys.argv[1] if len(sys.argv) > 1 else "AGENTS.md", "rb").read().decode("utf-8")
n = len(Tokenizer.from_pretrained("Qwen/Qwen3-1.7B").encode(text, add_special_tokens=False).ids)
print(f"{n} tokens ({'OK' if n <= LIMIT else 'OVER THE LIMIT, will be rejected'}; limit {LIMIT})")
sys.exit(0 if n <= LIMIT else 1)
