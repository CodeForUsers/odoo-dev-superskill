# odoo-dev-superskill

**Odoo Module Development Skill for AI Agents (16.0–20.0)** — version 1.3.0

![Version](https://img.shields.io/badge/Odoo-16.0%20%7C%2017.0%20%7C%2018.0%20%7C%2019.0%20%7C%2020.0-714B67?style=for-the-badge&logo=odoo&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)
[![skills.sh](https://skills.sh/b/CodeForUsers/odoo-dev-superskill)](https://skills.sh/CodeForUsers/odoo-dev-superskill)

A comprehensive AI agent skill providing scaffolding, refactoring tools, and architecture templates for Odoo module development. Enforces Odoo Community Association (OCA) coding standards, Odoo 20 official house rules, and security guidelines across Odoo versions 16.0 through 20.0.

## Table of Contents
- [Features](#features)
- [Installation](#installation)
- [Repository Structure](#repository-structure)
- [Usage](#usage)
- [Behavior Templates](#behavior-templates)
- [Odoo 20 Support & Official Skills Synergy](#odoo-20-support--official-skills-synergy)
- [Optional Agent Tooling](#optional-agent-tooling-codegraph--engram)
- [Key Version Differences](#key-version-differences)
- [Coverage & Limitations](#coverage--limitations)
- [Contributing](#contributing)
- [Author](#author)
- [License](#license)

## Features

- **Module Migration & Porting**: Automated version migrations and commit porting between branches using OCA tools (`oca-port` and `odoo-module-migrator`).
- **Module Scaffolding**: Command-line tools to generate complete, OCA-compliant Odoo modules.
- **Static Analysis & Refactoring**: Automated XML syntax upgrades (e.g., `attrs` to `invisible`) and anti-pattern detection.
- **Architecture Templates**: Boilerplates for OWL 2 components, POS offline architecture, B2B portals, and REST APIs.
- **Security & Performance**: Patterns for safe ORM bypassing (`cr.execute`), cache invalidation, and multi-company access rules.
- **E2E Testing**: Infrastructure templates for backend QUnit/Hoot testing and frontend Odoo Tours.
- **Behavior Templates**: Specialized agent behavior guides for scaffolding, migration, security, XML/UI, connectors, code review, and testing tasks.

## Installation

Version 1.3.0 ships two local surfaces: the Python CLI `odoo-superskill` and the npm skill installer.

### CLI (local)

From a clone of this repository:

```bash
pipx install .
# or
pip install -e .
```

Package metadata lives in [pyproject.toml](pyproject.toml). The Python package lives in [src/odoo_superskill](src/odoo_superskill). After install, `odoo-superskill --help` lists every subcommand.

### Skill copy

Copy the skill into the current workspace with either installer:

```bash
odoo-superskill skill install
# or
npx odoo-dev-superskill
```

Both commands write to `.agents/skills/odoo-dev-superskill` and copy `SKILL.md`, `README.md`, `LICENSE`, `skill-manifest.json`, `pyproject.toml`, `src/`, `bin/`, `references/`, `scripts/`, and `templates/`. Install the Python CLI with `pipx` or `pip` when agents should run `odoo-superskill`. The npm `bin` remains the skill file installer in [bin/install.js](bin/install.js).

### Prerequisites (for Migration Tools)

If you plan to use the automated version migration and porting scripts, install the required OCA tools directly from GitHub:

```bash
pip install git+https://github.com/OCA/oca-port.git
pip install git+https://github.com/OCA/odoo-module-migrator.git
```

## Repository Structure

```text
odoo-dev-superskill/
├── SKILL.md                          # Agent instructions and entry point
├── skill-manifest.json               # Skill capabilities manifest (JSON format)
├── pyproject.toml                    # Python package metadata (CLI 1.3.0)
├── src/odoo_superskill/              # Local CLI package
├── references/                       # Technical architecture guides
│   ├── agents/                       # Behavior templates (loaded on demand)
│   │   ├── scaffold-behavior.md      # Module creation behavior
│   │   ├── migration-behavior.md     # Version migration behavior
│   │   ├── security-behavior.md      # Security & access control behavior
│   │   ├── xml-ui-behavior.md        # Views, XPath, OWL behavior
│   │   ├── connector-behavior.md     # API & integration behavior
│   │   ├── review-behavior.md        # Code review behavior
│   │   └── testing-behavior.md       # Testing & QA behavior
│   ├── images/                       # Screen and terminal mockups
│   │   └── terminal-mockup.png       # CLI execution mockup image
│   ├── backend-rules.md              # Python conventions, SQL security, and performance
│   ├── cheatsheet-agent.md           # Compact token-efficient agent cheatsheet
│   ├── ecommerce-connectors.md       # Patterns for E-commerce integrations
│   ├── error-recipes.json            # Machine-readable linter remediation recipes
│   ├── frontend-ui-rules.md          # XML views, OWL, and POS rules
│   ├── maturity-levels.md            # Addon maturity definitions
│   ├── migrations-and-versions.md    # Changelogs, version matrix, and OpenUpgrade guide
│   └── testing.md                    # Testing guidelines (TransactionCase/Hoot)
├── scripts/                          # CI/CD and automation tools
│   ├── auto_migrate_full.py          # Orchestrates full migration pipeline
│   ├── autofix_linter.py             # Automatically applies linter fixes to files
│   ├── autofix_xml.py                # Legacy XML refactoring
│   ├── check_acls.py                 # Verifies models have an ACL entry
│   ├── check_anti_patterns.py        # Detects common anti-patterns
│   ├── check_test_coverage.py        # Verifies test existence & coverage
│   ├── create_migration.py           # Creates OpenUpgrade migration folder
│   ├── detect_odoo_version.py        # Detects Odoo version
│   ├── extract_translations.py       # Extracts translatable strings
│   ├── migrate_code_patterns.py      # Code pattern migration (odoo-module-migrator)
│   ├── port_addon.py                 # Port commits between branches (oca-port)
│   ├── scaffold_module.py            # Module generator
│   ├── validate_manifest.py          # Manifest validation
│   └── validate_repo_consistency.py  # Repository internal reference validator
└── templates/                        # OCA-compliant code boilerplates
    ├── controller.py.tpl             # Controller templates
    ├── controllers/                  # Advanced API controllers (REST, OpenAPI)
    ├── data/                         # Initial and demo XML data
    ├── infra/                        # CI/CD, Docker and pre-commit configs
    ├── integrations/                 # Queue jobs templates
    ├── manifest/                     # Versioned manifest templates
    ├── migrations/                   # OpenUpgrade migration scripts
    ├── model_skeleton.py.tpl         # Standard model template
    ├── models/                       # Standard models and mixins
    ├── pos/                          # POS OWL component extensions
    ├── readme_structure/             # OCA README templates
    ├── reports/                      # QWeb PDF and XLSX report actions
    ├── scripts/                      # External RPC client scripts
    ├── security/                     # ir.model.access and Multi-company rules
    ├── static/                       # OWL 2 components and SCSS styles
    ├── tests/                        # Backend & Frontend test templates
    ├── views/                        # XML views (tree, list, kanban, pivot, etc.)
    ├── website/                      # Snippets & portal controllers
    └── wizard.py.tpl                 # Transient model template
```

## Usage

![Terminal Mockup](references/images/terminal-mockup.png)

Once installed, standard AI coding agents (Claude Code, Cursor, Windsurf, Gemini) will automatically detect the `SKILL.md` file when operating in the workspace. The skill provides the agent with context regarding:
- Target Odoo versions and required syntax changes.
- Appropriate file structures for new modules.
- Linter and formatting rules.

Agents should use `odoo-superskill` when `command -v odoo-superskill` succeeds. If the CLI is not installed, fall back to the matching file under `scripts/`.

To detect the Odoo version:

```bash
odoo-superskill detect --json
```

To manually scaffold a module without an agent:

```bash
odoo-superskill scaffold \
    --name my_custom_module \
    --title "My Module" \
    --version 18.0 \
    --models my.custom.record \
    --output /path/to/addons/
```

To run the combined quality checks:

```bash
odoo-superskill check /path/to/addons/my_custom_module --version 18.0
```

To run a full Odoo module migration (code patterns + commit porting):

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

## Behavior Templates

The skill includes specialized behavior templates that AI agents load on demand depending on the task at hand. These live in `references/agents/` and are automatically triggered from `SKILL.md`:

| Template | When it activates |
|---|---|
| `scaffold-behavior.md` | Creating a new addon or scaffolding from scratch |
| `migration-behavior.md` | Migrating between Odoo versions (deprecated syntax, ORM, assets) |
| `security-behavior.md` | ACLs, `ir.rule`, `sudo()`, controllers, raw SQL |
| `xml-ui-behavior.md` | XML views, XPath, QWeb, OWL, frontend assets |
| `connector-behavior.md` | APIs, marketplaces, webhooks, import/export pipelines |
| `review-behavior.md` | Code review, quality audit, OCA compliance |
| `testing-behavior.md` | Tests, coverage strategy, QA |

Templates can be combined when a task spans multiple areas (e.g., a migration that also changes XML views).

## Odoo 20 Support & Official Skills Synergy

Starting with Odoo 20.0, the core [odoo/odoo](https://github.com/odoo/odoo) repository ships native agent skills under `skills/` following the [agentskills.io](https://agentskills.io) specification:
- `odoo-guidelines`: Official house rules for manifests, models, fields, ORM, controllers, XML, and tests.
- `odoo-review`: Two-pass code review workflow (House rules baseline pass + Sceptical colleague pass).
- `odoo-security`: Security sweeps covering `sudo()` escalation, `SQL(...)` parameters, domain injection, and routes.
- `odoo-web-guidelines`: Frontend architecture rules (organizing by feature, avoiding getters, Hoot test standards).

`odoo-dev-superskill` acts as an **overarching Super-Skill and Framework** that completely aligns with these official Odoo 20 house rules while adding:
1. **Multi-Version Backward & Forward Compatibility**: Seamless bridging across versions 16.0, 17.0, 18.0, 19.0, and 20.0.
2. **Automated Migration Suite**: OpenUpgrade script scaffolding, automated pattern replacement, and branch commit porting via `oca-port`.
3. **AST Quality Enforcement**: Ready-to-run verification via `odoo-superskill check` (fallback scripts: `validate_manifest.py`, `check_acls.py`, `check_anti_patterns.py`, `check_test_coverage.py`). XML rewrite is `odoo-superskill xml --version <ver>`.
4. **OCA Architecture Boilerplates**: E-commerce connectors (Amazon, eBay, Mirakl, Temu), Queue Jobs, and REST API controller templates.

## Optional Agent Tooling (Codegraph & Engram)

If `codegraph` or `engram` servers are active in your local agent MCP environment, agents can optionally leverage them to enhance efficiency:
- **Codegraph (Optional)** ([colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)): Speeds up codebase analysis by searching model inheritance, tracing method call paths, and resolving overloaded core definitions.
- **Engram (Optional)** ([Gentleman-Programming/engram](https://github.com/Gentleman-Programming/engram)): Automatically preserves local developer decisions, Odoo ORM bug resolution findings, and custom project-specific conventions between sessions.

## Key Version Differences

| Feature | 16.0 | 17.0 | 18.0 | 19.0 | 20.0 |
|---------|------|------|------|------|------|
| **List View Tag** | `<tree>` | `<tree>` | `<list>` * | `<list>` | `<list>` |
| **Conditional UI** | `attrs="{...}"` | `invisible="..."` | `invisible="..."` | `invisible="..."` | `invisible="..."` |
| **ORM / Domains** | `read_group()` | `read_group()` | `_read_group()` * | `_search_display_name`, `odoo.fields.Domain` * | `odoo.fields.Domain` |
| **Frontend Tests** | QUnit | QUnit | Hoot * | Hoot | Hoot (by feature) |
| **SQL Wrapper** | N/A | `SQL()` class | `SQL()` class | `SQL()` class | `SQL()` class |
| **Runtime Support** | Python 3.10+ | Python 3.10+ | Python 3.10+ | Python 3.11+ | Python 3.11–3.13 |

*\* Indicates a breaking change introduced in this version.*

## Coverage & Limitations

The skill is optimized for development, migrations, and quality assurance of Odoo modules, but has specific limitations:
- **No Production SysAdmin / DevOps**: Does not manage PostgreSQL clustering, Docker container deployment in production, or cloud provisioning.
- **Complex Data Migrations**: Does not automate complex database data migration logic that requires custom business analysis.
- **Proprietary/Closed Integrations**: Cannot build connectors for proprietary platforms without public SDKs or API documentation.
- **Human Review**: Recommended modifications to existing business workflows must be manually verified.

## Local testing

```bash
pip install -e .
python3 -m unittest discover -s tests -v
python3 scripts/validate_repo_consistency.py
odoo-superskill --help
```

`npm test` runs the unittest discovery command above. For scaffold and check smoke tests via the CLI, see `.github/workflows/ci.yml`.

## Contributing

We welcome contributions to expand our Odoo agent capabilities! To contribute:
1. **Adding Templates**: Place any new `.tpl` file inside the appropriate `templates/` subdirectory.
2. **Expanding References**: Technical guides must be placed in `references/` as markdown files.
3. **Updating the Skill**: Ensure all new files are cataloged in `SKILL.md` and `README.md`.
4. **Validation**: Always run the [local testing](#local-testing) commands before submitting a PR.

## Author
[David Carreres Gómez](https://github.com/CodeForUsers)

## License
This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
