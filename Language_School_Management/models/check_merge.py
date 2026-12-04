"""Run from the repository root:   python check_merge.py

1. lists every file that still contains Git conflict markers (<<<<<<< ======= >>>>>>>)
2. checks every .py and .xml file for syntax errors
3. checks that every file listed in a __manifest__.py 'data' exists
4. checks that every "from . import xxx" in an __init__.py has a matching file/folder
"""
import ast
import os
import re
import sys
import xml.dom.minidom

SKIP_DIRS = {'.git', '__pycache__', '.vscode', 'node_modules'}
TEXT_EXT = ('.py', '.xml', '.csv', '.md', '.txt', '.js', '.json')
problems = []


def walk():
    for root, dirs, files in os.walk('.'):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            yield os.path.join(root, name)


def read(path):
    with open(path, encoding='utf-8', errors='replace') as handle:
        return handle.read()


for path in walk():
    if not path.endswith(TEXT_EXT):
        continue
    text = read(path)

    # 1. conflict markers
    for number, line in enumerate(text.splitlines(), start=1):
        if re.match(r'^(<<<<<<< |=======$|>>>>>>> )', line):
            problems.append('CONFLICT MARKER  %s:%d  %s' % (path, number, line.strip()))

    # 2. syntax
    if path.endswith('.py'):
        try:
            ast.parse(text)
        except SyntaxError as error:
            problems.append('PYTHON SYNTAX    %s:%s  %s' % (path, error.lineno, error.msg))
    elif path.endswith('.xml'):
        try:
            xml.dom.minidom.parseString(text.encode('utf-8'))
        except Exception as error:  # noqa
            problems.append('XML SYNTAX       %s  %s' % (path, error))

for path in walk():
    folder = os.path.dirname(path)
    name = os.path.basename(path)

    # 3. manifest data files
    if name == '__manifest__.py':
        try:
            manifest = ast.literal_eval(read(path))
        except Exception as error:  # noqa
            problems.append('MANIFEST         %s  cannot be read: %s' % (path, error))
            continue
        for item in manifest.get('data', []) + manifest.get('demo', []):
            if not os.path.exists(os.path.join(folder, item)):
                problems.append('MISSING FILE     %s lists %s' % (path, item))

    # 4. __init__ imports
    if name == '__init__.py':
        for line in read(path).splitlines():
            match = re.match(r'^\s*from \. import (\w+)\s*$', line)
            if match:
                target = match.group(1)
                if not (os.path.exists(os.path.join(folder, target + '.py'))
                        or os.path.isdir(os.path.join(folder, target))):
                    problems.append('MISSING IMPORT   %s imports %s' % (path, target))

if problems:
    print('%d problem(s) found:\n' % len(problems))
    for item in problems:
        print(' -', item)
    sys.exit(1)
print('OK - no conflict markers, no syntax errors, manifests and imports are consistent.')