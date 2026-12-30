# Odoo Agent Cheatsheet

Quick reference for Odoo module development (v14.0 - v20.0). Strictly adhere to these rules.

## 1. Golden Rules (Mandatory)
* **No `cr.commit()`**: Never call commit outside migrations/crons.
* **Define access rows**: Every model needs a permission row in `security/ir.model.access.csv` (14.0-19.0) or `security/ir.access.csv` (20.0).
* **No SQL Injection**: Parameterize raw SQL: `cr.execute(query, params)`. Use `SQL()` class in 17.0+.
* **XML IDs**: Prefix all XML IDs with the technical module name (e.g. `<record id="module_name.view_id" ...>`).
* **Clean Errors**: Never use bare `except: pass`. Catch specific errors and log using `_logger`.

## 2. Version Syntax Matrix
| Version | List View | Conditional UI | Grouping ORM | Test Framework |
|---|---|---|---|---|
| **14.0** | `<tree>` | `attrs="{'invisible': [('state', '=', 'draft')]}"` | `read_group()` | QUnit |
| **15.0** | `<tree>` | `attrs="{'invisible': [('state', '=', 'draft')]}"` | `read_group()` | QUnit |
| **16.0** | `<tree>` | `attrs="{'invisible': [('state', '=', 'draft')]}"` | `read_group()` | QUnit |
| **17.0** | `<tree>` | `invisible="state == 'draft'"` | `read_group()` | QUnit / OWL 2 |
| **18.0** | `<list>` | `invisible="state == 'draft'"` | `_read_group()` | Hoot |
| **19.0** | `<list>` | `invisible="state == 'draft'"` | `_read_group()` | Hoot |
| **20.0** | `<list>` | `invisible="state == 'draft'"` | `_read_group()` | Hoot / Owl 3 |

## 3. Mandatory Workflow
Prefer `odoo-superskill` when `command -v odoo-superskill` succeeds. Otherwise fall back to the matching file under `scripts/`. Copy the skill with `odoo-superskill skill install`.

1. Detect version (git branch `20.0` wins over a stale manifest):
   * CLI: `odoo-superskill detect --json`
   * Fallback: `python3 scripts/detect_odoo_version.py --json`
   * Official OCA skills: `references/oca-skills.md`
   * Official Odoo 20 skills: `references/odoo-skills.md`
2. Scaffold:
   * CLI: `odoo-superskill scaffold --name <module> --title "<Title>" --version <ver> --models <model> --output <dir>`
   * Fallback: `python3 scripts/scaffold_module.py` with the same flags
3. Develop logic (models, views, security, tests).
4. Run validation:
   * CLI: `odoo-superskill check --version <ver> --json`
   * Security audit: `odoo-superskill audit --json`
   * Generate missing tests: `odoo-superskill generate-tests`
   * Validate translations: `odoo-superskill i18n-check`
   * Fallback:
     * `python3 scripts/check_anti_patterns.py --version <ver> --json`
     * `python3 scripts/check_acls.py --json`
     * `python3 scripts/check_rules.py --json`
     * `python3 scripts/check_controllers.py --json`
     * `python3 scripts/check_test_coverage.py --json`
     * `python3 scripts/validate_manifest.py --json`
     * `python3 scripts/generate_tests.py`
     * `python3 scripts/validate_po.py`
5. Apply auto-fixes:
   * CLI: `odoo-superskill fix <module>`
   * Fallback: `python3 scripts/autofix_linter.py <module>`

## 4. MCP Integrations (If Available)
* **Codegraph**: Use `codegraph_explore` to trace model inheritance (`_inherit`) and field extensions.
* **Engram**: Use `mem_save` to record complex Odoo bug resolutions and `mem_search` to find past conventions.
