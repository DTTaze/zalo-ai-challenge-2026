import json
import sys
from pathlib import Path

# Cấu hình root để import shared
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))
from shared.env_config import DATA_DIR

def parse_catalog(path):
    data = json.load(open(path, encoding='utf-8'))
    tools = {}
    for app in data.get('apps', []):
        aid = app['id']
        aname = app.get('name_vi', '')
        for t in app.get('tools', []):
            tools[t['name']] = {
                'name': t['name'],
                'app': aid,
                'app_name_vi': aname,
                'kind': t.get('kind', 'write'),
                'description': t.get('description', ''),
                'params': t.get('parameters', {})
            }
    return tools

t_tools = parse_catalog(DATA_DIR / 'train' / 'train_tools_catalog.json')
p_tools = parse_catalog(DATA_DIR / 'public_test' / 'public_test_tools_catalog.json')

all_names = sorted(set(t_tools) | set(p_tools))

lines = [
    '# Danh mục công cụ chi tiết (Tool Catalog)',
    '',
    '> Bảng tổng hợp toàn bộ 181 tools thực tế trích xuất từ `train_tools_catalog.json` và `public_test_tools_catalog.json`.',
    '',
    '| Tool Name | App | App Name (VI) | Kind | Splits | Description | Required Parameters | Optional Parameters |',
    '| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |'
]

for name in all_names:
    src = t_tools.get(name) or p_tools.get(name)
    splits = []
    if name in t_tools: splits.append('train')
    if name in p_tools: splits.append('public')
    split_str = ', '.join(splits)
    
    params = src['params']
    req = ', '.join(params.get('required', [])) or '-'
    props = params.get('properties', {})
    opt = ', '.join([p for p in props if p not in params.get('required', [])]) or '-'
    
    desc = src['description'].replace('\n', ' ').replace('|', '\\|')
    row = f"| `{name}` | `{src['app']}` | {src['app_name_vi']} | `{src['kind']}` | {split_str} | {desc} | `{req}` | `{opt}` |"
    lines.append(row)

Path('docs/tool_catalog.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
print(f"Generated docs/tool_catalog.md with {len(lines)} lines.")

