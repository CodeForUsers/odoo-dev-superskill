---
name: odoo-dev-superskill
description: >
  Expert guide for creating, reviewing, refactoring, and migrating Odoo modules
  in versions 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, and 20.0, strictly following OCA Guidelines
  and Odoo 20 official house rules. Use it when the user mentions: creating an Odoo
  module, inheriting models or views, writing security (ACL/`ir.rule` or 20.0 `ir.access`), migrating between
  Odoo versions (e.g., 16 to 18, 18 to 20), fixing tree/list view errors, reviewing Odoo
  code for anti-patterns, or developing e-commerce connectors (Amazon, eBay, WooCommerce,
  Mirakl, Temu). Also applies if the user pastes code with models.Model, _inherit,
  fields.Many2one, <tree>, <list>, or a __manifest__.py, without mentioning Odoo explicitly.
license: MIT
version: 1.4.5
compatibility: ["claude-code", "antigravity", "cursor", "windsurf", "codex-cli", "gemini-cli"]
---

# odoo-dev-superskill — Odoo Development Skill (14.0–20.0)

An expert skill enabling AI agents to generate, review, refactor, and migrate
Odoo modules from version 14.0 to 20.x, adhering to OCA Guidelines and Odoo 20
official house rules.

Skill version: **1.4.5**.

### Automation: CLI first, scripts as fallback

When `command -v odoo-superskill` succeeds, run automation through the CLI
(`odoo-superskill` plus a subcommand). When the CLI is not on `PATH`, fall back
to the matching file under `scripts/`. Both surfaces accept the same flags.

| Task | CLI (primary) | Script fallback |
|------|---------------|-----------------|
| Detect version | `odoo-superskill detect --json` | `python3 scripts/detect_odoo_version.py --json` |
| Scaffold | `odoo-superskill scaffold ...` | `python3 scripts/scaffold_module.py ...` |
| Validate | `odoo-superskill check --version <ver>` | `python3 scripts/validate_manifest.py`, `check_acls.py`, `check_anti_patterns.py`, `check_test_coverage.py` |
| Audit | `odoo-superskill audit --json` | `python3 scripts/check_acls.py --json`, `scripts/check_rules.py --json`, `scripts/check_controllers.py --json`, `scripts/check_anti_patterns.py --json` |
| Run module tests | `odoo-superskill test --database <db>` | `python3 scripts/run_odoo_tests.py --database <db>` |
| Generate tests | `odoo-superskill generate-tests [path] [--dry-run]` | `python3 scripts/generate_tests.py [path] [--dry-run]` |
| Check translations | `odoo-superskill i18n-check [path]` | `python3 scripts/validate_po.py [path]` |
| XML rewrite | `odoo-superskill xml --version <ver>` | `python3 scripts/autofix_xml.py --version <ver>` |
| Safe fixes | `odoo-superskill fix <module>` | `python3 scripts/autofix_linter.py <module>` |
| Full migration | `odoo-superskill migrate ...` | `python3 scripts/auto_migrate_full.py ...` |

Install the CLI from the GitHub release wheel:

```bash
pipx install https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/v1.4.5/odoo_superskill-1.4.5-py3-none-any.whl
```

or with `pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git`.
From a clone, `pipx install .` or `pip install -e .` also work. Copy the skill
files into a workspace only with `odoo-superskill skill install`. See
[skill-manifest.json](skill-manifest.json) for the full command catalog.

---

## 1. Version Detection (Mandatory First Step)

**Before writing a single line of code, determine the target Odoo version.**

### Detection Strategy

1. **Git branch**, when it is named after the series (`20.0` or `20.0-topic`).
   If the branch and the manifest disagree, trust the branch.
2. **Search for `__manifest__.py`** in the module directory. Extract the
   `MAJOR.MINOR` prefix from the `version` key (e.g., `20.0.1.0.0` → `20.0`).
3. If there is no manifest, check `requirements.txt` looking for `odoo>=18`, `odoo>=20`, or similar.
4. Automate the above steps:
   - If `command -v odoo-superskill` succeeds: `odoo-superskill detect --json`
   - Otherwise: `python3 scripts/detect_odoo_version.py --json`
5. **If there are no clues**, explicitly ask the user:
   > "Which Odoo version are you developing for? (14.0 / 15.0 / 16.0 / 17.0 / 18.0 / 19.0 / 20.0)"

The detected version determines:
- The list view tag (`<tree>` in 14/15/16/17, `<list>` in 18/19/20).
- Which ORM methods to use and which are deprecated.
- The frontend testing framework (QUnit vs Hoot).
- Domain syntax (`odoo.fields.Domain` vs legacy prefix domains).
- Access files (`ir.model.access.csv` + `ir.rule` through 19.0, `ir.access.csv` on 20.0).

Check `references/migrations-and-versions.md` for the full breakdown of differences.

---

## 2. Standard Workflow (6 Steps)

Follow these 6 steps in order for any Odoo development task:

| Step | Action | Tool/Reference |
|------|--------|----------------|
| 1 | **Detect target Odoo version** | `odoo-superskill detect --json` (fallback: `scripts/detect_odoo_version.py --json`), section 1 |
| 2 | **Generate module structure** | `odoo-superskill scaffold` (fallback: `scripts/scaffold_module.py`), `templates/manifest/`, `templates/readme_structure/` |
| 3 | **Write Python model(s)** | `templates/model_skeleton.py.tpl`, `references/backend-rules.md` |
| 4 | **Write views, security, and data** | `references/frontend-ui-rules.md`, `references/backend-rules.md` |
| 5 | **Auto-verify** with validation | `odoo-superskill check --version <ver>` (fallback: `scripts/validate_manifest.py`, `scripts/check_acls.py`, `scripts/check_anti_patterns.py`, `scripts/check_test_coverage.py`); security audit: `odoo-superskill audit --json` (fallback: `scripts/check_acls.py`, `scripts/check_rules.py`, `scripts/check_controllers.py`, `scripts/check_anti_patterns.py`) |
| 6 | **Declare module maturity level** | `references/maturity-levels.md` |

---

## 3. Universal Development Rules (All Versions)

These rules govern Odoo module development. They are classified by urgency level:

### Mandatory (Must Follow)
1. **Never use `cr.commit()`** outside of crons or migration scripts.
2. **Never use bare `except: pass`** — catch specific exceptions and log with `_logger`.
3. **Always define access rows** for every new model: `ir.model.access.csv` on
   14.0-19.0, `ir.access.csv` on 20.0.
4. **Never execute raw SQL** without parameterization — use `cr.execute(query, params)` or `SQL()` (17+).
5. **Prefix XML IDs** with the technical module name: `<module_name>.view_<model>_form`.
6. **In `<record>` tags, place `id` before `model`** (Odoo 20 house standard).

### Recommended (Best Practices)
7. **Respect the attribute order** in model classes (see `references/backend-rules.md`).
8. **One model per Python file**, except for very small auxiliary models.
9. **Include tests** — minimum one test class per model with basic CRUD operations. Use `TransactionCase` through 19.0 and `BaseCommon` on 20.0.
10. **Document with OCA README** — use the structure from `templates/readme_structure/`.
11. **Version correctly** — format `MAJOR.MINOR.PATCH.BUILD` tied to the Odoo version (e.g. `20.0.1.0.0`).
12. **Static literals for translations** — through 19.0 use `_()`; on 20.0 use `self.env._(...)` with kwargs or `%s`. Keep plain ASCII punctuation.

---

## 4. Key Differences by Version

| Version | List View Tag | Conditional UI | Key ORM Change | Frontend | Runtime |
|---------|---------------|----------------|----------------|----------|---------|
| 14.0 | `<tree>` | `attrs="{...}"` | `name_get()`, no `Command` | QUnit | Python 3.7+ |
| 15.0 | `<tree>` | `attrs="{...}"` | `Command` helpers, `assets` | QUnit | Python 3.7+ |
| 16.0 | `<tree>` | `attrs="{...}"` | Improvements in `read_group` | OWL 1/2 transition | Python 3.10+ |
| 17.0 | `<tree>` | `invisible="..."` | Secure `SQL()` wrapper | OWL 2 consolidated | Python 3.10+ |
| 18.0 | `<list>` (**breaking**) | `invisible="..."` | `_read_group` replaces `read_group` | Hoot replaces QUnit | Python 3.10+ |
| 19.0 | `<list>` | `invisible="..."` | `_search_display_name`, GROUPING SETS, `odoo.fields.Domain` | OWL 2 continuity | Python 3.11+ |
| 20.0 | `<list>` | `invisible="..."` | `self.env._`, `SQL()`, `ir.access` | Owl 3, Hoot | Python 3.11–3.13 |

> **Golden Rule**: Before generating any view, check this table and use
> `<tree>` or `<list>` according to the target version. **Never assume a default.**

For full details on each version, check `references/migrations-and-versions.md`.

### Synergy with official OCA and Odoo 20 skills
If the official OCA skills are installed, read [references/oca-skills.md](references/oca-skills.md) and load the matching skill from [OCA/oca-skills](https://github.com/OCA/oca-skills) for git, guidelines, security audit, web rules, migration, or PR review.

If the official Odoo 20 skills are installed, read [references/odoo-skills.md](references/odoo-skills.md) and load the matching skill from [odoo/odoo](https://github.com/odoo/odoo) `skills/`: `odoo-guidelines`, `odoo-web-guidelines`, `odoo-security`, `odoo-review`, `odoo-git`, and `odoo-stable-policy`. Those six skills are installed together. `odoo-dev-superskill` follows those house rules while expanding them with:
- **OCA Multi-version standards** across versions 14.0 through 20.0.
- **Automated Scaffolding & Migration tooling** (`odoo-superskill scaffold`, `odoo-superskill migrate`; fallback: `scaffold_module.py`, `auto_migrate_full.py`).
- **AST quality inspection & autofixers** (`odoo-superskill check`; fallback: `validate_manifest.py`, `check_acls.py`, `check_anti_patterns.py`, `check_test_coverage.py`). Security audit is `odoo-superskill audit --json` (fallback: `scripts/check_acls.py`, `scripts/check_rules.py`, `scripts/check_controllers.py`, `scripts/check_anti_patterns.py`). XML rewrite is `odoo-superskill xml --version <ver>` (fallback: `python3 scripts/autofix_xml.py --version <ver>`).
- **E-commerce & marketplace connector architectures** (Amazon, eBay, Mirakl, Temu).

### Target Version Examples (Few-Shot Reasoning)
* **Example 1 (New Module v20.0)**:
  * *Request*: "Create a new Odoo 20.0 module with a list view."
  * *Action*: Generate the list view using the `<list>` tag instead of `<tree>`, place `id` before `model` in `<record>`, write access in `security/ir.access.csv`, and use `20.0.1.0.0` manifest.
* **Example 2 (XML View Migration to v18.0+)**:
  * *Request*: "Migrate this view with `attrs="{'invisible': [('state', '=', 'draft')]}"` and `<tree>` to Odoo 20."
  * *Action*: Refactor `<tree>` to `<list>`, and conditional visibility to `invisible="state == 'draft'"`.
* **Example 3 (Ambiguous version context)**:
  * *Request*: "Generate model logic for this addon." (No manifest exists, no version specified).
  * *Action*: Run `odoo-superskill detect --json` first (fallback: `python3 scripts/detect_odoo_version.py --json`). If the version is still undetermined, ask: *"Which Odoo version are you developing for? (14.0 / 15.0 / 16.0 / 17.0 / 18.0 / 19.0 / 20.0)"*.

---

## 5. Behavior templates

If the task is creating a new addon or scaffolding a module from scratch, read `references/agents/scaffold-behavior.md`.

If the task involves migration between Odoo versions or adaptation of deprecated syntax, read `references/agents/migration-behavior.md`.

If the task affects access rights, record rules, sudo usage, SQL queries, controllers, or security-sensitive logic, read `references/agents/security-behavior.md`.

If the task involves XML views, XPath inheritance, QWeb, OWL components, assets, or frontend behavior, read `references/agents/xml-ui-behavior.md`.

If the task involves APIs, marketplaces, webhooks, import/export flows, or external integrations, read `references/agents/connector-behavior.md`.

If the task is reviewing an existing module for quality, structure, maintainability, or OCA alignment, read `references/agents/review-behavior.md`.

If the task is about tests, coverage, validation flows, or QA strategy, read `references/agents/testing-behavior.md`.

These files are complementary to the global skill behavior. They do not replace the version matrix or general references, and they can be combined if a task touches multiple areas (e.g., a migration with XML view changes).

---

## 6. References Index

Refer to these consolidated guides for technical specifications. **Avoid scanning multiple files; use these curated references directly:**

| Reference | Description |
|-----------|-------------|
| [backend-rules.md](references/backend-rules.md) | Attribute ordering, Python exceptions, raw SQL safety, caching, ACLs, `ir.access`, record rules, and controller security |
| [frontend-ui-rules.md](references/frontend-ui-rules.md) | tree vs list views, xpath selection, indentation, XML IDs, Owl 2/3 development, and POS architecture |
| [migrations-and-versions.md](references/migrations-and-versions.md) | Version compatibility matrix, API changelog (v14-20), and OCA migration/OpenUpgrade guidelines |
| [testing.md](references/testing.md) | Backend TransactionCase/`BaseCommon` and frontend Hoot test patterns |
| [oca-skills.md](references/oca-skills.md) | When to load the official OCA agent skills and which Odoo 20 facts were checked in source |
| [odoo-skills.md](references/odoo-skills.md) | When to load the official Odoo 20 agent skills and which house-rule APIs were checked in source |
| [ecommerce-connectors.md](references/ecommerce-connectors.md) | Integration patterns for Amazon, eBay, WooCommerce, Mirakl, and Temu |
| [maturity-levels.md](references/maturity-levels.md) | Addon readiness checklists (Alpha, Beta, Stable, Mature) |
| [error-recipes.json](references/error-recipes.json) | Machine-readable linter remediation recipes |
| [cheatsheet-agent.md](references/cheatsheet-agent.md) | Compact, token-efficient agent quick-reference |

> **Note**: For the CLI command catalog and the script fallbacks, read [skill-manifest.json](skill-manifest.json) at the repository root.

---

## 7. Advanced Agent Tooling (Optional: Codegraph & Engram)

If `codegraph` or `engram` servers are active in your MCP environment, leverage them to improve speed, precision, and context persistence:

### Codegraph (Code Intelligence)
* **Code Navigation & Search**: Avoid raw grep or manual file reading. Use `codegraph_explore` to inspect how Odoo models are inherited or extended (e.g., searching for `_inherit = "res.partner"`).
* **Call Graph Analysis**: Before refactoring or renaming ORM methods, call `codegraph_callers` or `codegraph_impact` to assess what references will break.
* **Overloaded Definition Search**: For common Odoo methods like `write` or `create`, use `codegraph_node` (with `includeCode`) to view all definitions in a single call instead of browsing multiple files.

### Engram (Persistent Memory)
* **Session Persistence**: Proactively record architectural choices, resolved Odoo framework bugs, or custom guidelines for this repository using `mem_save`.
* **Search History**: Use `mem_search` at the start of a session or when encountering an obscure ORM error to see if it was resolved previously.
* **Session Summaries**: Call `mem_session_summary` before ending your turn to keep a record of completed and pending tasks.

