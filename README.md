<div align="center">

# odoo-dev-superskill

**Odoo Module Development Skill for AI Agents (14.0–20.0)** · version 1.4.5

Scaffold, check, audit, test, and migrate OCA-compliant Odoo modules from one skill and one CLI.

[![CI](https://github.com/CodeForUsers/odoo-dev-superskill/actions/workflows/ci.yml/badge.svg)](https://github.com/CodeForUsers/odoo-dev-superskill/actions/workflows/ci.yml)

![Status: Beta](https://img.shields.io/badge/status-beta-yellow)

![Odoo](https://img.shields.io/badge/Odoo-14.0%20%7C%2015.0%20%7C%2016.0%20%7C%2017.0%20%7C%2018.0%20%7C%2019.0%20%7C%2020.0-714B67?style=for-the-badge&logo=odoo&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)
[![skills.sh](https://skills.sh/b/CodeForUsers/odoo-dev-superskill)](https://skills.sh/CodeForUsers/odoo-dev-superskill)

[Quick start](#quick-start) · [CLI](#cli-commands) · [AI agents](#use-with-ai-agents) · [GitHub Action](#github-action) · [FAQ](#faq) · [Versions](#odoo-version-differences)

</div>

`odoo-dev-superskill` is an Odoo agent skill plus the `odoo-superskill` CLI. It gives Cursor, Claude Code, Windsurf, Gemini CLI, Codex CLI, and Antigravity the version rules, security checks, and OCA templates for modules from 14.0 to 20.0: `<tree>` vs `<list>`, `attrs` vs `invisible`, ACL / `ir.rule` coverage through 19.0, `ir.access.csv` on 20.0, controller `auth`/`csrf`, and the ORM changes across those series. Developers run the same checks from the terminal.

Version 1.4.5 ships the Python CLI `odoo-superskill` and the skill files in this repository.

## Table of contents

- [What is odoo-dev-superskill?](#what-is-odoo-dev-superskill)
- [Why this repository](#why-this-repository)
- [Quick start](#quick-start)
- [CLI commands](#cli-commands)
- [Use with AI agents](#use-with-ai-agents)
- [GitHub Action](#github-action)
- [Odoo version differences](#odoo-version-differences)
- [Odoo 20 and official skills](#odoo-20-and-official-skills)
- [Repository structure](#repository-structure)
- [FAQ](#faq)
- [Limitations](#limitations)
- [Local testing](#local-testing)
- [Contributing](#contributing)
- [Author](#author)
- [License](#license)

## What is odoo-dev-superskill?

`odoo-dev-superskill` is a local skill and CLI for creating, reviewing, testing, and migrating Odoo modules from 14.0 to 20.0. The skill file [SKILL.md](SKILL.md) tells an agent which Odoo syntax and OCA rules to follow. The CLI runs the same scaffold, check, audit, translation, test, and migration commands on disk.

Use it when you need a module that already has ACL, views, and tests; a check that catches the wrong list-view tag for the target version; or a migration path that still respects 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, and 20.0 differences.

## Why this repository

Odoo module work usually breaks in the same places: the wrong view tag for the target version, a model with no ACL, a public JSON route, a migration that still uses 16.0 syntax, or generated code that uses an API from the wrong series. This repository keeps those rules in `SKILL.md` and in checkers you can run from the terminal.

| You need to | What you run |
|---|---|
| Create a module that already has security, views, and tests | `odoo-superskill scaffold` |
| Catch manifest, ACL, anti-pattern, and coverage problems | `odoo-superskill check` |
| Review `ir.rule`, controllers, and raw SQL | `odoo-superskill audit` |
| Generate missing model tests or validate translations | `odoo-superskill generate-tests`, `odoo-superskill i18n-check` |
| Run the module tests against a database | `odoo-superskill test --database <db>` |
| Move a module between Odoo versions | `odoo-superskill migrate` |

Compatible agents, from [SKILL.md](SKILL.md): Claude Code, Antigravity, Cursor, Windsurf, Codex CLI, and Gemini CLI.

## Quick start

From the GitHub release:

```bash
pipx install https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/v1.4.5/odoo_superskill-1.4.5-py3-none-any.whl
```

From the GitHub repository:

```bash
pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git
```

From a clone of this repository:

```bash
pipx install .
# or
pip install -e .
```

Then copy the skill into the current workspace and check a module:

```bash
odoo-superskill skill install
odoo-superskill detect --json
odoo-superskill check /path/to/addons/my_custom_module --version 18.0
```

`skill install` writes to `.agents/skills/odoo-dev-superskill` and copies `SKILL.md`, `README.md`, `LICENSE`, `skill-manifest.json`, `pyproject.toml`, `src/`, `bin/`, `references/`, `scripts/`, and `templates/`.

Package metadata lives in [pyproject.toml](pyproject.toml). The Python package lives in [src/odoo_superskill](src/odoo_superskill). After install, `odoo-superskill --help` lists every subcommand.

Migration and porting also need the OCA tools:

```bash
pip install git+https://github.com/OCA/oca-port.git
pip install git+https://github.com/OCA/odoo-module-migrator.git
```

## CLI commands

Agents should use `odoo-superskill` when `command -v odoo-superskill` succeeds. If the CLI is not installed, fall back to the matching file under `scripts/`.

| Command | Purpose |
|---|---|
| `detect` | Detect the Odoo version of a module or project |
| `scaffold` | Create an OCA-style module |
| `manifest` | Validate `__manifest__.py` |
| `acls` | Check access-row coverage (`ir.model.access.csv` or 20.0 `ir.access.csv`) |
| `anti-patterns` | Check common Odoo anti-patterns |
| `coverage` | Check test coverage |
| `check` | Run manifest, ACL, anti-pattern, and coverage checks |
| `audit` | Run ACL, record-rule, controller, and anti-pattern checks |
| `test` | Run module tests with `odoo-bin` |
| `generate-tests` | Write missing `TransactionCase` tests |
| `xml` | Rewrite version-specific XML |
| `fix` | Apply safe linter fixes |
| `i18n` | Extract translatable strings into a POT file |
| `i18n-check` | Validate PO and POT files |
| `migrate-create` | Scaffold migration scripts |
| `migrate-patterns` | Migrate code patterns with `odoo-module-migrator` |
| `port` | Port commits between branches with `oca-port` |
| `migrate` | Run the full migration pipeline |
| `consistency` | Validate links and paths in the skill docs |
| `skill install` | Copy skill files into a workspace |

### Create and inspect

```bash
odoo-superskill scaffold \
    --name my_custom_module \
    --title "My Module" \
    --version 18.0 \
    --models my.custom.record \
    --output /path/to/addons/
```

```bash
odoo-superskill check /path/to/addons/my_custom_module --version 18.0
odoo-superskill audit /path/to/addons/my_custom_module --json
```

`check` runs manifest, ACL, anti-pattern, and coverage checks. `audit` runs ACL, `ir.rule`, controller, and anti-pattern checks.

### Tests and translations

```bash
odoo-superskill generate-tests /path/to/addons/my_custom_module
odoo-superskill i18n-check /path/to/addons/my_custom_module
odoo-superskill test /path/to/addons/my_custom_module --database my_db
```

`generate-tests` writes a missing `tests/test_<model>.py` and leaves existing test files in place. `i18n-check` reports unpaired `msgid`/`msgstr` entries, a missing `i18n/<module>.pot` when the module calls `_()` or `self.env._()`, and empty `msgstr` values in language `.po` files. A freshly scaffolded module includes `_()` or `self.env._()` calls and no POT file, so run `odoo-superskill i18n` before `i18n-check`.

`test` needs a local `odoo-bin` and a database. If `--database` is missing, the command exits `2`. If `odoo-bin` is missing, it exits `1` with `Error: odoo-bin is not installed`.

### Migrate

```bash
odoo-superskill migrate \
    --source origin/16.0 \
    --target origin/18.0 \
    --module my_custom_module \
    --repo ./
```

Script fallbacks for the same operations:

```bash
python3 scripts/detect_odoo_version.py --json
python3 scripts/scaffold_module.py \
    --name my_custom_module \
    --title "My Module" \
    --version 18.0 \
    --models my.custom.record \
    --output /path/to/addons/
python3 scripts/auto_migrate_full.py \
    --source origin/16.0 \
    --target origin/18.0 \
    --module my_custom_module \
    --repo ./
```

## Use with AI agents

Once the skill is in the workspace, the agent loads [SKILL.md](SKILL.md) and then the matching file under [references/agents](references/agents):

| Template | When it activates |
|---|---|
| `scaffold-behavior.md` | Creating a new addon or scaffolding from scratch |
| `migration-behavior.md` | Migrating between Odoo versions |
| `security-behavior.md` | ACLs, `ir.rule`, `sudo()`, controllers, raw SQL |
| `xml-ui-behavior.md` | XML views, XPath, QWeb, OWL, frontend assets |
| `connector-behavior.md` | APIs, marketplaces, webhooks, import/export pipelines |
| `review-behavior.md` | Code review, quality audit, OCA compliance |
| `testing-behavior.md` | Tests, coverage strategy, QA |

The compact agent sheet is [references/cheatsheet-agent.md](references/cheatsheet-agent.md). Templates can be combined when a task spans more than one area.

If Codegraph or Engram are available in the agent environment, they stay optional:

- **Codegraph** ([colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)) traces `_inherit`, method call paths, and overloaded core definitions.
- **Engram** ([Gentleman-Programming/engram](https://github.com/Gentleman-Programming/engram)) keeps project decisions and Odoo bug notes between sessions.

## GitHub Action

The composite Action `.github/actions/odoo-superskill-check/action.yml` runs `odoo-superskill check` and `odoo-superskill audit --json` on a module.

Required inputs:

- `module-path`: path to the Odoo module
- `odoo-version`: target Odoo version (for example `18.0`)

The Action installs the CLI with:

```bash
pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git
```

A module workflow can call:

```yaml
- uses: actions/checkout@v5
- uses: CodeForUsers/odoo-dev-superskill/.github/actions/odoo-superskill-check@main
  with:
    module-path: my_custom_module
    odoo-version: "18.0"
```

The generated workflow template lives in [templates/infra/github_actions_test.yml.tpl](templates/infra/github_actions_test.yml.tpl).

## Odoo version differences

| Feature | 14.0 | 15.0 | 16.0 | 17.0 | 18.0 | 19.0 | 20.0 |
|---------|------|------|------|------|------|------|------|
| **List view tag** | `<tree>` | `<tree>` | `<tree>` | `<tree>` | `<list>` * | `<list>` | `<list>` |
| **Conditional UI** | `attrs="{...}"` | `attrs="{...}"` | `attrs="{...}"` | `invisible="..."` | `invisible="..."` | `invisible="..."` | `invisible="..."` |
| **ORM / domains** | `name_get()`, x2many tuples | `Command` | `read_group()` | `read_group()` | `_read_group()` * | `_search_display_name`, `odoo.fields.Domain` * | `odoo.fields.Domain` |
| **Frontend tests** | QUnit | QUnit | QUnit | QUnit | Hoot * | Hoot | Hoot (by feature) |
| **SQL wrapper** | N/A | N/A | N/A | `SQL()` class | `SQL()` class | `SQL()` class | `SQL()` class |
| **Access files** | `ir.model.access.csv` | `ir.model.access.csv` | `ir.model.access.csv` | `ir.model.access.csv` | `ir.model.access.csv` | `ir.model.access.csv` | `ir.access.csv` * |
| **Frontend** | QWeb `qweb` key | assets | OWL 1/2 | OWL 2 | OWL 2 | OWL 2 | Owl 3 |
| **Runtime support** | Python 3.7+ | Python 3.7+ | Python 3.10+ | Python 3.10+ | Python 3.10+ | Python 3.11+ | Python 3.11–3.13 |

\* Breaking change introduced in that version.

The longer matrix is in [references/migrations-and-versions.md](references/migrations-and-versions.md).

## Odoo 20 and official skills

Starting with Odoo 20.0, [odoo/odoo](https://github.com/odoo/odoo) ships native agent skills under `skills/`, following the [agentskills.io](https://agentskills.io) specification:

- `odoo-guidelines`: manifests, models, fields, ORM, controllers, XML, and tests
- `odoo-review`: house-rules pass plus a sceptical review pass
- `odoo-security`: `sudo()`, `SQL(...)`, domain injection, and routes
- `odoo-web-guidelines`: frontend architecture and Hoot tests
- `odoo-git`: commit messages, target branch, and pull-request hygiene
- `odoo-stable-policy`: what a change may do on a released version versus master

Install those six skills together. The mapping from this repository is in [references/odoo-skills.md](references/odoo-skills.md).

The OCA also publishes official agent skills at [OCA/oca-skills](https://github.com/OCA/oca-skills): `oca-guidelines`, `oca-web-guidelines`, `oca-audit-security`, `oca-migrate-addon`, `oca-review-pr`, and `oca-git`. Load those skills when they are installed. This repository does not vendor their text.

`odoo-dev-superskill` follows those Odoo 20 and OCA house rules. It also covers 14.0–19.0, the migration pipeline, `odoo-superskill check`, and the OCA templates in this repository. On 20.0 the scaffold writes `security/ir.access.csv`. Official OCA skills currently start at 16.0; this repository carries the 14.0 and 15.0 rules itself.

## Repository structure

```text
odoo-dev-superskill/
├── SKILL.md                          # Agent instructions and entry point
├── skill-manifest.json               # Skill capabilities manifest
├── pyproject.toml                    # Python package metadata (CLI 1.4.5)
├── src/odoo_superskill/              # Local CLI package
├── references/                       # Architecture guides and agent templates
├── scripts/                          # Checkers, scaffold, i18n, tests, migration
└── templates/                        # OCA-compliant code boilerplates
```

<details>
<summary>Full tree</summary>

```text
odoo-dev-superskill/
├── SKILL.md
├── skill-manifest.json
├── pyproject.toml                    # Python package metadata (CLI 1.4.5)
├── src/odoo_superskill/
├── references/
│   ├── agents/
│   │   ├── scaffold-behavior.md
│   │   ├── migration-behavior.md
│   │   ├── security-behavior.md
│   │   ├── xml-ui-behavior.md
│   │   ├── connector-behavior.md
│   │   ├── review-behavior.md
│   │   └── testing-behavior.md
│   ├── images/
│   │   └── terminal-mockup.png
│   ├── backend-rules.md
│   ├── cheatsheet-agent.md
│   ├── ecommerce-connectors.md
│   ├── error-recipes.json
│   ├── frontend-ui-rules.md
│   ├── maturity-levels.md
│   ├── migrations-and-versions.md
│   ├── oca-skills.md
│   ├── odoo-skills.md
│   └── testing.md
├── scripts/
│   ├── auto_migrate_full.py
│   ├── autofix_linter.py
│   ├── autofix_xml.py
│   ├── check_acls.py
│   ├── check_anti_patterns.py
│   ├── check_controllers.py
│   ├── check_rules.py
│   ├── check_test_coverage.py
│   ├── create_migration.py
│   ├── detect_odoo_version.py
│   ├── extract_translations.py
│   ├── generate_tests.py
│   ├── migrate_code_patterns.py
│   ├── port_addon.py
│   ├── run_odoo_tests.py
│   ├── scaffold_module.py
│   ├── validate_manifest.py
│   ├── validate_po.py
│   └── validate_repo_consistency.py
└── templates/
    ├── controller.py.tpl
    ├── controllers/
    ├── data/
    ├── infra/
    ├── integrations/
    ├── manifest/
    ├── migrations/
    ├── model_skeleton.py.tpl
    ├── models/
    ├── pos/
    ├── readme_structure/
    ├── reports/
    ├── scripts/
    ├── security/
    ├── static/
    ├── tests/
    ├── views/
    ├── website/
    └── wizard.py.tpl
```

</details>

## FAQ

### How do I install odoo-superskill 1.4.5?

Install the published wheel, or run `pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git`. From a clone, `pipx install .` and `pip install -e .` also work.

### What is the difference between `check` and `audit`?

`odoo-superskill check` runs manifest, ACL, anti-pattern, and coverage checks. `odoo-superskill audit` runs ACL, record-rule, controller, and anti-pattern checks. On 20.0 those record rules live in `ir.access.csv`. The two commands cover different reports; running both gives the fuller picture.

### Which Odoo versions does this skill support?

14.0, 15.0, 16.0, 17.0, 18.0, 19.0, and 20.0. Detect the target version first. The list view uses `<tree>` on 14.0, 15.0, 16.0, and 17.0, and `<list>` on 18.0, 19.0, and 20.0.

### Can developers run these checks from the terminal?

Yes. Install the CLI and run `scaffold`, `check`, `audit`, `generate-tests`, `i18n-check`, `test`, and `migrate`. Cursor, Claude Code, and the other listed agents can load the same skill files.

### How does this relate to the official Odoo 20 skills?

Odoo 20 ships `odoo-guidelines`, `odoo-web-guidelines`, `odoo-security`, `odoo-review`, `odoo-git`, and `odoo-stable-policy` in the core repository. Install those six skills together. This skill follows those house rules and adds multi-version coverage, checkers, and OCA templates.

## Limitations

- Production sysadmin work is out of scope: PostgreSQL clustering, production Docker, and cloud provisioning.
- Complex data migrations that need a business analysis are not generated automatically.
- Connectors for closed platforms need a public SDK or API documentation.
- Suggested changes to an existing business workflow still need a human review.

## Local testing

```bash
pip install -e .
python3 -m unittest discover -s tests -v
python3 scripts/validate_repo_consistency.py
odoo-superskill --help
```

For scaffold and check smoke tests via the CLI, see `.github/workflows/ci.yml`.

## Contributing

1. Put new `.tpl` files in the matching `templates/` subdirectory.
2. Put technical guides in `references/`.
3. Catalog new files in `SKILL.md` and `README.md`.
4. Run the [local testing](#local-testing) commands before opening a pull request.

## Author

[David Carreres Gómez](https://github.com/CodeForUsers)

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
