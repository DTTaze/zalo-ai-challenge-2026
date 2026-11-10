with open('src/data/query_tools.py', encoding='utf-8') as f:
    for i, line in enumerate(f):
        if 'variant' in line.lower() or 'compare' in line.lower():
            if 'def ' in line or 'require' in line or 'raise' in line:
                print(f'{i+1}: {line.strip()}')

