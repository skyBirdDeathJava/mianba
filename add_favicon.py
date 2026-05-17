import os

static_dir = r'e:\trae_project\mianba\backend\static'
favicon_tag = '<link rel="icon" href="/static/mianbar.png" type="image/png">\n'

for filename in os.listdir(static_dir):
    if filename.endswith('.html'):
        filepath = os.path.join(static_dir, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if 'rel="icon"' not in content:
            content = content.replace('<title>', '<title>\n    ' + favicon_tag + '    ')
            with open(filepath, 'w',