"""Builds the public exam site.

python3 tool/exam/build.py site

Writes site/index.html (the exam page) and site/questions.json (the bank,
generated from assets/content, so prices follow the daily sync).
"""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'site')
os.makedirs(out, exist_ok=True)

subprocess.run(
    [sys.executable, os.path.join(here, 'gen.py'),
     os.path.join(root, 'assets', 'content'), os.path.join(out, 'questions.json')],
    check=True,
)

page = open(os.path.join(here, 'index.html'), encoding='utf-8').read()
head = (
    '<!doctype html>\n<html lang="ar" dir="rtl">\n<head>\n'
    '<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
    '<meta name="description" content="امتحان تدريبي لموظف الفرع: المنتجات والأسعار، الأكواد، '
    'الإجراءات، المحفظة، الحسابات، والتعامل مع العملاء.">\n'
    '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}'
    'body{margin:0}[hidden]{display:none!important}</style>\n'
    '</head>\n<body>\n'
)
with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as f:
    f.write(head + page + '\n</body>\n</html>\n')
open(os.path.join(out, '.nojekyll'), 'w').close()
print('site ->', out)
