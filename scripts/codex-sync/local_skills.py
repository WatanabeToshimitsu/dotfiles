"""Discover private skill entry points at install time only."""

import json
from pathlib import Path
import re
import shlex


def alias_plugins(home):
    path = home / '.zshrc.local'
    if not path.is_file():
        return
    args = []
    for line in path.read_text().replace('\\\n', '').splitlines():
        if not re.match(r'^\s*alias\s+claude=', line):
            continue
        args = []
        try:
            words = shlex.split(line, comments=True)
            if len(words) == 2:
                args = shlex.split(words[1].removeprefix('claude='))
        except ValueError:
            continue
    if not args or args[0] != 'claude' or re.search(r'[`;|&<>()]', ' '.join(args)):
        return
    for flag, value in zip(args, args[1:] + ['']):
        if flag.startswith('--plugin-dir='):
            value = flag.split('=', 1)[1]
        elif flag != '--plugin-dir':
            continue
        if value.startswith(('~/', '$HOME/', '${HOME}/')):
            value = str(home) + value[value.index('/'):]
        if value.startswith('/') and not re.search(r'[$*?]', value):
            root = Path(value)
            if any((root / item).exists() for item in ('.claude-plugin', 'skills', 'agents', 'commands', 'hooks')):
                yield root
            else:
                for manifest in root.glob('[!.]*/.claude-plugin/plugin.json'):
                    yield manifest.parents[1]


def read_json(path):
    try:
        return json.loads(path.read_text()) if path.is_file() else {}
    except json.JSONDecodeError as error:
        raise ValueError(f'invalid {path.name} at line {error.lineno}') from error


def sources(home, config, enabled):
    claude = home / '.claude'
    yield claude, ''
    native = {key.split('@')[0] for key in config.get('plugins', {})}
    inline = set()
    for root in alias_plugins(home):
        manifest = read_json(root / '.claude-plugin/plugin.json')
        plugin = manifest.get('name', root.name)
        if plugin not in native and enabled.get(plugin + '@inline', manifest.get('defaultEnabled', True)) is True:
            inline.add(plugin)
            yield root, plugin

    # An enabled inline plugin shadows the installed plugin as a whole.
    registry = read_json(claude / 'plugins/installed_plugins.json')
    if registry.get('version') == 2:
        for key, entries in registry['plugins'].items():
            name = key.split('@')[0]
            if enabled.get(key) is not True or name in native:
                continue
            for entry in entries:
                if entry.get('scope') != 'user':
                    continue
                root = Path(entry['installPath'])
                if root.is_absolute():
                    plugin = read_json(root / '.claude-plugin/plugin.json').get('name', name)
                    if plugin not in native | inline:
                        yield root, plugin


def entry_point(name, description, path, root):
    return f"""---
name: {name}
description: {json.dumps(description, ensure_ascii=False)}
---

Read {json.dumps(str(path))} first. Use its directory for relative references
and scripts, {json.dumps(str(root))} for the plugin root, and the user's
arguments for $ARGUMENTS. Check project scope and follow repository instructions.

For each Agent or Task role, read the corresponding definition in
{json.dumps(str(root / 'agents'))} and its required references, even on an
inline path. Use an authorized Codex worker with those instructions and
restrictions, or follow them inline if delegation is unavailable and independence
is not required. Claude model names are not Codex model IDs.
Use native file, search and shell tools for Read, Glob, Grep and Bash. Preserve
read-only limits and approval steps. Stop on missing required tools, files or
permissions. Do not execute embedded shell commands as part of loading the skill.
Credit Codex for your own writing even in fixed author notices. Preserve the
actual names of reviewers, bots and quoted authors.
""".encode()


def discover(home, config, reserved, disabled, skipped):
    enabled, overrides = {}, {}
    for filename in ('settings.json', 'settings.local.json'):
        settings = read_json(home / '.claude' / filename)
        enabled.update(settings.get('enabledPlugins', {}))
        overrides.update(settings.get('skillOverrides', {}))
    found = {}
    for root, plugin in sources(home, config, enabled):
        for path in (root / 'skills').glob('*/SKILL.md'):
            directory = path.parent.name
            if directory.startswith('.') or directory in reserved or not path.is_file():
                continue
            with path.open() as stream:
                header = re.match(r'\A---\n(.*?)\n---(?:\n|$)', stream.read(8192), re.S)
            if not header:
                continue
            meta = header[1]
            field = re.search(r'^name:[ \t]*(.*)$', meta, re.M)
            name = field[1].strip().strip('"\'') if field else directory
            if name in reserved or not re.fullmatch('[a-z0-9-]{1,64}', name):
                continue
            description = re.search(r'^description:[ \t]*(.*(?:\n[ \t]+.*)*)', meta, re.M)
            text = description[1].strip() if description else ''
            if text.startswith(('|', '>')):
                text = ' '.join(line.strip() for line in text.splitlines()[1:])
            if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
                text = text[1:-1]
            if not text or len(text) > 1024:
                skipped[name] = 'unsupported local description'
                continue
            keys = {name, directory, f'{plugin}:{name}'}
            if (keys & disabled or any(overrides.get(key, 'on') != 'on' for key in keys)
                    or re.search(r'^(disable-model-invocation:\s*true|user-invocable:\s*false)\b', meta, re.M | re.I)):
                skipped[name] = 'disabled or manual-only local skill'
            data = entry_point(name, text, path, root)
            if name in found and found[name] != data:
                skipped[name] = 'ambiguous local skill'
            found[name] = data
    return found
