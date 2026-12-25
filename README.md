# Hunknote

[![PyPI](https://img.shields.io/pypi/v/hunknote)](https://pypi.org/project/hunknote/)
[![Tests](https://github.com/nash911/hunknote/actions/workflows/tests.yml/badge.svg)](https://github.com/nash911/hunknote/actions/workflows/tests.yml)
[![Python](https://img.shields.io/pypi/pyversions/hunknote)](https://pypi.org/project/hunknote/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/nash911/hunknote/blob/main/LICENSE)

**Your AI agent changed 40 files. Turn that into 5 clean commits.**

Hunknote is a command-line tool that splits a pile of mixed changes into small, logical git commits and writes the message for each one. You see the plan before anything is committed.

![Hunknote splitting mixed changes into clean commits](https://raw.githubusercontent.com/nash911/hunknote/main/docs/assets/compose-demo.gif)

<sub>Real run with `gpt-6-luna`. The wait for the LLM is shortened.</sub>

Say you have nine changed files: a new feature, a bug fix, a library swap, a deleted module and a README edit.

```console
$ git add -A
$ hunknote compose --style conventional

  1. build(dependencies): Replace requests with httpx
     (3 hunks, 3 files)
  2. chore: Remove XML export module
     (1 hunks, 1 file)
  3. feat(links): Support expiring links
     (5 hunks, 3 files)
  4. fix(links): Accept dashes and underscores in generated slugs
     (2 hunks, 2 files)
  5. docs: Add installation instructions
     (1 hunks, 1 file)
```

The feature and the bug fix are both in `links.py`. Hunknote put them in separate commits, each with its own tests, and kept `poetry.lock` with the library swap.

<sub>Plan made by `gpt-6-luna` for the sample project in [`scripts/demo`](https://github.com/nash911/hunknote/tree/main/scripts/demo), shortened to the summary. Results vary by model and from run to run.</sub>

## Install

```bash
# Linux (x86-64) and macOS (Apple Silicon), no Python needed
curl -fsSL https://hunknote.com/install.sh | bash

# Homebrew
brew install nash911/tap/hunknote

# Any platform with Python 3.11+
pipx install hunknote
```

## Get started

```bash
hunknote init                # choose an LLM provider and enter your API key

git add -A                   # stage what you want to commit
hunknote compose             # preview the commits
hunknote compose --commit    # create them, after you confirm
```

Only one change to commit? Hunknote writes a single message too:

```bash
hunknote                     # write a message for the staged changes
hunknote -e                  # edit it
hunknote commit              # commit with it
```

## Is it safe?

- **Nothing happens without you.** `hunknote compose` only shows a plan. Commits are made when you add `--commit` and confirm.
- **Only staged changes are committed.** Unstaged edits and untracked files are left alone.
- **Nothing staged is lost.** If the LLM forgets a change, Hunknote adds it to a commit, then checks the result against what you staged.
- **Failures are recoverable.** If a commit fails, whatever wasn't committed is staged again, and you get the command to undo the commits already made.
- **Some files are never split.** Lock files, binaries, documents, very large files, deletions and renames each go whole into one commit.

Always review the plan. LLMs make mistakes, and an individual commit may not build or pass tests on its own.

## What is sent to the LLM?

Hunknote talks directly to the provider you choose, with your own API key.

- **`hunknote compose`** sends your branch name, recent commit titles, the names of the staged files, how they import each other, and up to five changed lines from each block of changes.
- **`hunknote`** sends your branch name, recent commit titles, file names and the staged diff.
- **Files on your [ignore list](https://github.com/nash911/hunknote/blob/main/docs/FEATURES.md#ignore-patterns)** never have their contents sent, only their names and, in compose, their sizes. The same goes for lock files, binaries and documents in compose. Common lock files are on the ignore list by default.

API keys are stored in your system keychain.

## Features

- **Seven providers:** Anthropic, OpenAI, Google Gemini, Mistral, Cohere, Groq and OpenRouter. [Models](https://github.com/nash911/hunknote/blob/main/docs/FEATURES.md#llm-providers)
- **Five commit styles:** default, Conventional Commits, blueprint (detailed sections), ticket-prefixed and Linux kernel. [Styles](https://github.com/nash911/hunknote/blob/main/docs/FEATURES.md#style-profiles)
- **Automatic scopes** such as `feat(api)`, worked out from file paths, including monorepos. [Scopes](https://github.com/nash911/hunknote/blob/main/docs/FEATURES.md#scope-inference)
- **Explain the why:** `hunknote --intent "Fix race condition in login"` guides the message. [Intent](https://github.com/nash911/hunknote/blob/main/docs/FEATURES.md#intent-channel)
- **Merge commits** are detected and described. [Merges](https://github.com/nash911/hunknote/blob/main/docs/FEATURES.md#merge-detection)
- **Caching:** run it again on the same staged changes and the saved result is reused, with no API call.
- **Works as a git command:** `git hunknote compose`.

Useful `compose` options:

| Option | What it does |
|--------|--------------|
| `-c, --commit` | Create the commits |
| `-y, --yes` | Skip the confirmation |
| `--max-commits N` | Limit the number of commits (default: 6) |
| `--style NAME` | Choose a commit style for this run |
| `--show C1` | Show the full diff of one planned commit |
| `-r, --regenerate` | Ask for a new plan |

See the [full documentation](https://github.com/nash911/hunknote/blob/main/docs/FEATURES.md) for every command and setting.

## Development

```bash
git clone https://github.com/nash911/hunknote.git
cd hunknote
poetry install
poetry run pytest
```

Found a bug, or a change that was split badly? Please [open an issue](https://github.com/nash911/hunknote/issues). Examples of bad splits are especially helpful.

## License

[MIT](https://github.com/nash911/hunknote/blob/main/LICENSE)
