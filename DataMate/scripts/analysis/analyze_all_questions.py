import json
import re
from pathlib import Path
from collections import Counter

train_path = Path('datasets/train/questions.jsonl')
pub_path = Path('datasets/public_test/questions.jsonl')

questions = []
for p in [train_path, pub_path]:
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            if line.strip():
                data = json.loads(line)
                questions.append((p.name, data.get('question', '')))

print(f'Total questions loaded: {len(questions)}')

# 1. Detect emojis and special symbols
emoji_pattern = re.compile(
    r"[\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]|[\u2b50-\u2b55]|[\u203c-\u2049]|[\u25aa-\u25fe]"
)

emojis_found = Counter()
questions_with_emojis = []

for src, q in questions:
    found = emoji_pattern.findall(q)
    if found:
        emojis_found.update(found)
        questions_with_emojis.append((src, q))

print(f'\nTotal questions with emojis: {len(questions_with_emojis)}')
print('Emojis found:', emojis_found.most_common(20))
print('\nSample questions with emojis:')
for src, q in questions_with_emojis[:5]:
    print(f'  [{src}] {q}')

# 2. Token frequency analysis for slang, teencode, dialect terms
# Tokenize into words
word_counter = Counter()
for src, q in questions:
    # clean emoji first
    clean_q = emoji_pattern.sub('', q).lower()
    words = re.findall(r'[a-zà-ỹ0-9_]+', clean_q)
    word_counter.update(words)

# Look for suspicious or frequent short slang words
slang_candidates = [
    'ktra', 'jum', 'giùm', 'gium', 'z', 'hôm ni', 'hom ni', 'bữa ni', 'bua ni',
    'bữa qua', 'bua qua', 'hôm qua', 'hqua', 'hnay', 'dthu', 'dt', 'bn', 'bnhiu', 'bnhieu',
    'chuyển khoản', 'ck', 'tiền mặt', 'tm', 'order', 'bill', 'đơn', 'đc', 'dc', 'k', 'ko',
    'hok', 'vs', 'trc', 'nv', 'sp', 'kh', 'ad', 'shop', 'mình', 'e', 'ê', 'ta', 'nhi', 'nhỉ',
    'coi', 'check', 'xem', 'th(\d+)', 'q(\d+)', 'rứa', 'chi', 'mô', 'tê', 'mần', 'bữa tê',
    'hôm tê', 'nãy', 'hồi nãy', 'bữa nay', 'bua nay', 'chừng mô', 'bao lăm'
]

print('\n=== CHECKING SPECIFIC SLANG / DIALECT / TEENCODE OCCURRENCES ===')
for slang in slang_candidates:
    cnt = 0
    samples = []
    pattern = re.compile(r'\b' + slang + r'\b', re.IGNORECASE)
    for src, q in questions:
        if pattern.search(q):
            cnt += 1
            if len(samples) < 2:
                samples.append(q)
    if cnt > 0:
        print(f"'{slang}': {cnt} times. E.g.: {samples[0]}")

