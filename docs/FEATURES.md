# Hunknote Documentation

> Turn a pile of mixed changes into small, logical git commits

---

## Introduction

Hunknote is a command-line tool that uses an LLM to split a pile of mixed changes into small, logical git commits and write the message for each one. This is called **Compose Mode**. You see the plan before anything is committed.

It works for one change or many:

- **Single change?** Generate a polished commit message instantly in the style of your choice
- **Mixed changes?** Let Compose split them into logical, atomic commits automatically

### Why Hunknote?

**The Problem**: Developers often accumulate multiple unrelated changes before committing. Manually splitting these into atomic commits is tedious — you need to carefully stage hunks, write messages for each, and ensure nothing gets lost.

**The Solution**: Hunknote's Compose Mode analyzes your entire diff, understands which changes belong together, and creates a clean commit stack automatically:

```
Your staged changes              What Compose creates
─────────────────────────        ────────────────────
 M src/auth.py                   C1: feat(auth): Add login endpoint
 M src/api.py                    C2: fix(api): Handle null responses  
 M README.md                     C3: docs: Update API documentation
 M tests/test_auth.py            C4: test(auth): Add login tests
```

### Key Capabilities

| Capability | Description                                                                       |
|------------|-----------------------------------------------------------------------------------|
| **Compose Mode** | Split staged changes into atomic commits |
| **Smart Caching** | No redundant API calls for unchanged staged changes |
| **Multi-LLM Support** | 7 providers: Anthropic, OpenAI, Google, Mistral, Cohere, Groq, OpenRouter         |
| **Style Profiles** | Default, Blueprint, Conventional Commits, Ticket-prefixed, Kernel-style           |
| **Smart Scope** | Automatic scope detection from file paths                                         |
| **Intent Channel** | Guide message framing with explicit context                                       |
| **Merge Detection** | Automatic merge commit message generation                                         |

---

## Getting Started

### Installation

**Linux (x86-64) and macOS (Apple Silicon), no Python needed**

```bash
curl -fsSL https://hunknote.com/install.sh | bash
```

**Homebrew**

```bash
brew install nash911/tap/hunknote
```

**From PyPI, on any platform with Python 3.11+**

```bash
pipx install hunknote
```

**Alternative: Install from source**

```bash
git clone https://github.com/nash911/hunknote.git
cd hunknote
poetry install
```

**Verify installation**

```bash
hunknote --help
git hunknote --help
```

### Initial Setup

Run the interactive configuration wizard:

```bash
hunknote init
```

This will:
1. Prompt you to select an LLM provider
2. Let you choose a model
3. Securely store your API key

Configuration is saved to `~/.hunknote/`.

> **Tip**: You can reconfigure anytime by running `hunknote init` again.

### Your First Commit Message

```bash
# 1. Stage your changes
git add <files>

# 2. Generate a commit message
hunknote

# 3. Review and commit
hunknote commit
```

That's it! Hunknote analyzes your staged changes and generates an appropriate commit message.

---

## Core Concepts

### How Hunknote Works

1. **Collect Context**: Gathers branch name, staged files, diff, and recent commits
2. **Apply Filters**: Leaves out the content of files on your ignore list, such as lock files
3. **Check Cache**: Returns cached message if changes haven't changed
4. **Call LLM**: Sends context to your configured LLM provider
5. **Render Message**: Formats the response according to your style profile
6. **Cache Result**: Stores the message for reuse

### Message Structure

Generated messages follow git best practices:

```
<Title line - imperative mood>

- <Bullet point describing a change>
- <Bullet point describing another change>
- <Additional details as needed>
```

**Example output:**

```
Add user authentication feature

- Implement login and logout endpoints
- Add session management middleware
- Create user model with password hashing
```

### Caching

Hunknote caches messages to avoid redundant API calls:

- **Cache hit**: Same staged changes → uses cached message (no API call)
- **Cache miss**: Different changes → generates new message
- **Manual bypass**: Use `--regenerate` to force new generation
- **Auto-invalidate**: Cache clears after successful commit

Cache files are stored in `<repo>/.hunknote/`.

---

## Commands

### Generate Message

```bash
hunknote [OPTIONS]
```

Generate a commit message from staged changes.

**Options:**

| Option | Short | Description |
|--------|-------|-------------|
| `--edit` | `-e` | Open message in editor |
| `--regenerate` | `-r` | Force regenerate, ignore cache |
| `--debug` | `-d` | Show debug info (cache, tokens, scope) |
| `--json` | `-j` | Show raw JSON response from LLM |
| `--intent TEXT` | `-i` | Provide context to guide message framing |
| `--intent-file PATH` | | Load intent from file |
| `--style NAME` | | Override style profile |
| `--scope TEXT` | | Force a specific scope |
| `--no-scope` | | Disable scope |
| `--scope-strategy NAME` | | Choose how scope is inferred (auto, monorepo, path-prefix, mapping, none) |
| `--max-diff-chars N` | | Maximum characters of the staged diff to send (default: 50000) |
| `--ticket TEXT` | | Force ticket key (e.g., PROJ-123) |

**Examples:**

```bash
# Basic generation
hunknote

# Edit before viewing
hunknote -e

# Force regeneration
hunknote -r

# Use conventional commits style
hunknote --style conventional

# Provide intent context
hunknote --intent "Fix race condition in session handling"

# Debug mode
hunknote -d
```

---

### Commit

```bash
hunknote commit [OPTIONS]
```

Commit staged changes using the generated message.

**Options:**

| Option | Short | Description |
|--------|-------|-------------|
| `--yes` | `-y` | Skip confirmation prompt |

**Workflow:**

```bash
# 1. Generate message
hunknote

# 2. (Optional) Edit message
hunknote -e

# 3. Commit with confirmation
hunknote commit

# Or commit immediately (for scripts)
hunknote commit -y
```

> **Note**: If there is no message yet, or your staged changes have changed since it was written, nothing is committed and you're asked to run `hunknote` first. This also applies with `--yes`.

---

### Init

```bash
hunknote init
```

Initialize hunknote with interactive setup.

**What it configures:**
- LLM provider selection
- Model selection
- API key (securely stored)

**Configuration files created:**
- `~/.hunknote/config.yaml` - Settings
- API keys are stored securely in the system keychain

---

### Config

Manage global configuration.

#### Show Configuration

```bash
hunknote config show
```

Displays current provider, model, and settings.

#### Set Provider

```bash
# Interactive model selection
hunknote config set-provider google

# Specify model directly
hunknote config set-provider anthropic --model claude-sonnet-5-6
```

#### Set API Key

```bash
hunknote config set-key google
hunknote config set-key anthropic
```

#### List Providers

```bash
hunknote config list-providers
```

#### List Models

```bash
# All providers
hunknote config list-models

# Specific provider
hunknote config list-models google
```

---

### Style

Manage commit message style profiles.

#### List Styles

```bash
hunknote style list
```

Shows available profiles with descriptions.

#### Show Style Details

```bash
hunknote style show conventional
```

Shows format template and example output.

#### Set Style

```bash
# Set globally
hunknote style set conventional

# Set for current repo only
hunknote style set ticket --repo
```

---

### Ignore

Manage ignore patterns for the current repository.

#### List Patterns

```bash
hunknote ignore list
```

#### Add Pattern

```bash
hunknote ignore add "*.log"
hunknote ignore add "build/*"
```

#### Remove Pattern

```bash
hunknote ignore remove "*.log"
```

---

## Compose Mode

Compose mode splits your staged changes into a clean stack of atomic commits.

### Overview

Instead of one large commit, compose analyzes your changes and creates multiple focused commits:

```
Staged mix of changes
         ↓
    hunknote compose
         ↓
┌─────────────────────┐
│ C1: feat(auth): ... │
│ C2: fix(api): ...   │
│ C3: docs: ...       │
└─────────────────────┘
```

### Basic Usage

```bash
# Preview the proposed commit stack
hunknote compose

# Execute and create commits
hunknote compose --commit

# Skip confirmation
hunknote compose --commit --yes
```

### How It Works

1. **Collects changes**: Reads everything you have staged. Unstaged and untracked files are left alone
2. **Parses diff**: Breaks down into files and hunks with stable IDs
3. **Plans commits**: LLM determines how to split changes logically
4. **Validates plan**: Ensures all hunks are assigned, no duplicates
5. **Executes**: Applies patches and creates commits (if `--commit`)

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `--max-commits` | 6 | Maximum commits in the plan |
| `--style` | config | Style profile for messages |
| `-c, --commit` | false | Execute and create commits |
| `-y, --yes` | false | Skip confirmation |
| `--dry-run` | false | Force preview mode |
| `-r, --regenerate` | false | Ignore cache, regenerate plan |
| `-j, --json` | false | Show cached plan JSON |
| `--from-plan PATH` | | Load plan from file |
| `--debug` | false | Show diagnostics |
| `--show ID` | | Show the full diff of one planned commit (e.g. `--show C1`) |

### Caching

Compose caches plans to avoid redundant LLM calls:

- Cache key: `diff content + style + max_commits`
- Use `-r` to force regeneration
- Use `-j` to inspect cached plan
- Cache invalidates after successful execution

### Safety

**Preview mode (default)**: No git modifications

**Commit mode**: Includes recovery mechanisms
- Only staged changes are committed. Unstaged and untracked files are left alone
- If the LLM leaves out a staged change, it is added to a commit
- If a commit fails, whatever wasn't committed is staged again
- Prints the command to undo commits that were already created

Always review the plan. An individual commit may not build or pass tests on its own.

### Limitations

- **Staged changes only**: Stage what you want to commit first, including new files (`git add <file>`)
- **Whole files**: Lock files, ignored files, binaries, documents, files over 500 KB, deletions and renames are each committed whole, in a single commit
- **Large diffs**: May hit token limits

### Examples

```bash
# Preview only
hunknote compose

# Use conventional style
hunknote compose --style conventional

# Limit to 3 commits
hunknote compose --max-commits 3

# Execute without confirmation
hunknote compose -c -y

# Force regenerate
hunknote compose -r

# Debug mode
hunknote compose --debug
```

---

## Style Profiles

Hunknote supports multiple commit message formats.

### Default

Standard format with title and bullet points.

```
Add user authentication feature

- Implement login and logout endpoints
- Add session management middleware
```

**Usage:** `hunknote` or `hunknote --style default`

---

### Blueprint

Comprehensive format with structured sections.

```
feat(auth): Add user authentication

Implement secure user authentication with JWT tokens
and session management for the API.

Changes:
- Add login and logout endpoints
- Implement JWT token validation

Implementation:
- Create auth middleware in hunknote/auth.py

Testing:
- Add unit tests for auth flow

Notes:
- Requires REDIS_URL for production
```

**Allowed sections:** Changes, Implementation, Testing, Documentation, Notes, Performance, Security, Config, API

**Usage:** `hunknote --style blueprint`

---

### Conventional

[Conventional Commits](https://www.conventionalcommits.org/) specification.

```
feat(auth): Add user authentication

- Implement login and logout endpoints
- Add session management middleware

Refs: PROJ-123
```

**Valid types:** feat, fix, docs, refactor, perf, test, build, ci, chore, style, revert

**Usage:** `hunknote --style conventional`

---

### Ticket

Ticket-prefixed format for issue tracking.

```
PROJ-123 Add user authentication

- Implement login endpoint
- Add session management
```

**Formats:**
- Prefix (default): `PROJ-123 subject`
- Prefix with scope: `PROJ-123 (auth) subject`
- Suffix: `subject (PROJ-123)`

**Usage:** `hunknote --style ticket --ticket PROJ-123`

> **Tip**: Hunknote can extract tickets from branch names automatically.

---

### Kernel

Linux kernel commit style.

```
auth: Add user authentication

- Implement login endpoint
```

**Usage:** `hunknote --style kernel --scope auth`

---

### Style Configuration

Configure in `~/.hunknote/config.yaml`:

```yaml
style:
  profile: conventional
  include_body: true
  max_bullets: 6
  wrap_width: 72

  # Blueprint options
  blueprint:
    section_titles: [Changes, Implementation, Testing]

  # Conventional options
  conventional:
    types: [feat, fix, docs, refactor, test]

  # Ticket options
  ticket:
    key_regex: "([A-Z][A-Z0-9]+-\\d+)"
    placement: prefix
```

---

## Scope Inference

Hunknote automatically detects scope from your staged files.

### Strategies

#### Auto (Default)

Tries all strategies and uses the best match.

```bash
hunknote --scope-strategy auto
```

#### Monorepo

Detects scope from monorepo directory structures.

```
packages/auth/src/login.py → scope: auth
apps/web/components/Button.js → scope: web
```

**Recognized roots:** packages/, apps/, libs/, modules/, services/, plugins/, workspaces/

```bash
hunknote --scope-strategy monorepo
```

#### Path-Prefix

Uses the most common path segment.

```
api/routes.py → scope: api
api/models.py → scope: api
```

```bash
hunknote --scope-strategy path-prefix
```

#### Mapping

Uses explicit path-to-scope configuration.

```yaml
scope:
  strategy: mapping
  mapping:
    "src/api/": api
    "src/web/": ui
```

```bash
hunknote --scope-strategy mapping
```

#### None

Disables scope inference.

```bash
hunknote --scope-strategy none
# or
hunknote --no-scope
```

### Precedence

Scope is determined in order (first wins):

1. `--scope <value>` CLI flag
2. `--no-scope` CLI flag
3. LLM suggested scope
4. Heuristics-based inference
5. No scope

### Debug

```bash
hunknote --debug
```

Shows: strategy used, inferred scope, confidence, final scope.

---

## Intent Channel

Provide explicit context to guide commit message framing.

### Usage

```bash
# Direct text
hunknote --intent "Fix race condition in session handling"

# From file
hunknote --intent-file ./context.txt

# Both combined
hunknote --intent "Primary reason" --intent-file ./details.txt
```

### How It Works

- Intent is injected into the LLM prompt
- Guides framing, not technical facts
- Diff content takes precedence over intent
- Different intents generate different messages (cached separately)

### When to Use

| Scenario | Example |
|----------|---------|
| Non-obvious fix | "Fix memory leak under high load" |
| Business context | "Requested by security team" |
| Refactor motivation | "Prepare for API v2 migration" |
| Bug reference | "Fixes support ticket #1234" |

---

## Merge Detection

Hunknote automatically detects merge states.

### Detected States

| State | Detection | Behavior |
|-------|-----------|----------|
| Merge in progress | `.git/MERGE_HEAD` exists | Type: `merge` |
| Conflict resolution | MERGE_HEAD + resolved conflicts | Type: `merge` |
| Normal commit | No MERGE_HEAD | Normal type selection |

### Merge Message Format

```
merge(auth): Merge branch feature-auth into main

Integrate the feature-auth branch which adds user
authentication with JWT tokens.

Changes:
- Add login and logout endpoints
- Implement JWT token validation
```

---

## LLM Providers

### Supported Providers

| Provider | API Key Variable | Description |
|----------|------------------|-------------|
| **Anthropic** | `ANTHROPIC_API_KEY` | Claude models, high quality |
| **OpenAI** | `OPENAI_API_KEY` | GPT models, versatile |
| **Google** | `GOOGLE_API_KEY` | Gemini models, fast |
| **Mistral** | `MISTRAL_API_KEY` | European provider |
| **Cohere** | `COHERE_API_KEY` | Enterprise focused |
| **Groq** | `GROQ_API_KEY` | Ultra-fast inference |
| **OpenRouter** | `OPENROUTER_API_KEY` | 200+ models via single API |

### Popular Models

**Anthropic**
- claude-haiku-5-5
- claude-sonnet-5-6
- claude-opus-5-6
- claude-fable-5-2

**OpenAI**
- gpt-6-luna
- gpt-6.1-terra
- gpt-6.2-sol
- gpt-6.3-astra

**Google**
- gemini-3.5-flash-lite
- gemini-3.8-flash
- gemini-helium
- gemini-4-neon
- gemini-4-carbon

**Mistral**
- mistral-5-flash
- mistral-5-nano
- mistral-small-latest
- mistral-large-4-0

**Cohere**
- command-a-plus-05-2026

**Groq**
- openai/gpt-oss-20b
- openai/gpt-oss-120b

### API Key Resolution

Keys are resolved in order:

1. System keychain (via `keyring` library) — primary storage
2. Environment variables / `.env` file — fallback

---

## Configuration

### Global Configuration

Location: `~/.hunknote/`

**config.yaml**

```yaml
# Required
provider: google
model: gemini-3.5-flash-lite

# Optional
max_tokens: 1500
temperature: 0.3  # Not sent to models that don't support it
editor: code --wait

# Ignored in all repositories, in addition to each repository's own list
default_ignore:
  - "*.generated.ts"
```

**API Keys (System Keychain)**

API keys are stored securely in your operating system's keychain (e.g., GNOME Keyring on Linux, Keychain on macOS) using the `keyring` library. Set keys via:

```bash
hunknote config set-key google
```

### Repository Configuration

Location: `<repo>/.hunknote/`

**config.yaml**

```yaml
# Style settings
style:
  profile: conventional

# Scope settings
scope:
  strategy: monorepo

# Ignore patterns
ignore:
  - poetry.lock
  - "*.min.js"
  - ".idea/*"
```

### Precedence

Settings apply in order (later overrides earlier):

1. Built-in defaults
2. Global config
3. Repository config
4. CLI flags

---

## Ignore Patterns

Keep the content of matching files out of what is sent to the LLM, to save tokens and focus on code. Matching files that you staged are still committed. Compose commits each one whole, in a single commit.

### Pattern Syntax

| Pattern | Matches |
|---------|---------|
| `poetry.lock` | Exact filename |
| `*.log` | Files ending in .log |
| `build/*` | Files in build directory |

### Default Patterns

```yaml
ignore:
  # Lock files
  - poetry.lock
  - package-lock.json
  - yarn.lock
  - Cargo.lock
  - go.sum

  # Build artifacts
  - "*.min.js"
  - "*.min.css"
  - "*.map"

  # Binary/compiled
  - "*.pyc"
  - "*.so"
  - "*.dll"

  # IDE
  - ".idea/*"
  - ".vscode/*"
```

### Managing Patterns

```bash
# List current patterns
hunknote ignore list

# Add pattern
hunknote ignore add "*.log"

# Remove pattern
hunknote ignore remove "*.log"
```

---

## Editor Integration

### Default Editor Selection

Hunknote looks for editors in order:

1. `editor` setting in `~/.hunknote/config.yaml`
2. `$EDITOR` environment variable
3. gedit, if it is installed
4. nano
5. vi

For an editor that opens in its own window, add the option that makes it wait until you close the file, such as `code --wait`.

### Usage

```bash
# Edit generated message
hunknote -e
```

---

## Git Integration

### Git Subcommand

Hunknote works as a git subcommand:

```bash
git hunknote
git hunknote -e
git hunknote commit -y
```

### Context Collected

Hunknote analyzes:

- **Branch name** - Current branch
- **Staged files** - Files staged for commit
- **Change types** - New, modified, deleted, renamed
- **Recent commits** - Last 5 commits for context
- **Staged diff** - Actual code changes

---

## Troubleshooting

### No Staged Changes

```bash
# Error: No staged changes
git add <files>
hunknote
```

### API Key Not Found

```bash
# Option 1: Set via CLI
hunknote config set-key google

# Option 2: Environment variable
export GOOGLE_API_KEY=your-key
```

### Cache Not Updating

```bash
# Force regeneration
hunknote -r
```

### Debug Mode

```bash
hunknote -d
```

Shows: cache status, tokens, staged files, scope inference.

### Raw JSON

```bash
hunknote -j
```

Shows the raw LLM response for debugging.

### Help

```bash
hunknote --help
hunknote config --help
hunknote compose --help
```

---

## Requirements

- **Python**: 3.11+ (not needed for the installer or Homebrew versions)
- **Git**: Any recent version
- **API Key**: At least one LLM provider

---

## License

MIT License - see [LICENSE](https://github.com/nash911/hunknote/blob/main/LICENSE) for details.

---

<p align="center">
  <strong>Hunknote</strong> — Turn a pile of mixed changes into small, logical git commits
</p>
