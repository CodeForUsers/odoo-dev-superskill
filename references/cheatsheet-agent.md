# Odoo Agent Cheatsheet

Quick reference for Odoo module development (v16.0 - v20.0). Strictly adhere to these rules.

## 1. Golden Rules (Mandatory)
* **No `cr.commit()`**: Never call commit outside migrations/crons.
* **Define ACLs**: Every model must have a line in `security/ir.model.access.csv`.
* **No SQL Injection**: Parameterize raw SQL: `cr.execute(query, params)`. Use `SQL()` class in 17.0+.
* **XML IDs**: Prefix all XML IDs with the technical module name (e.g. `<record id="module_name.view_id" ...>`).
* **Clean Errors**: Never use bare `except: pass`. Catch specific errors and log using `_logger`.

## 2. Version Syntax Matrix
| Version | List View | Conditional UI | Grouping ORM | Test Framework |
|---|---|---|---|---|
| **16.0** | `<tree>` | `attrs="{'invisible': [('state', '=', 'draft')]}"` | `read_group()` | QUnit |
| **17.0** | `<tree>` | `invisible="state == 'draft'"` | `read_group()` | QUnit / OWL 2 |
| **18.0** | `<list>` | `invisible="state == 'draft'"` | `_read_group()` | Hoot |
| **19.0** | `<list>` | `invisible="state == 'draft'"` | `_read_group()` | Hoot |
| **20.0** | `<list>` | `invisible="state == 'draft'"` | `_read_group()` | Hoot |

## 3. Mandatory Workflow
Prefer `odoo-superskill` when `command -v odoo-superskill` succeeds. Otherwise fall back to the matching file under `scripts/`. Install the CLI with the GitHub wheel (`pipx install https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/v1.3.1/odoo_superskill-1.3.1-py3-none-any.whl`) or `pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git`. Copy the skill only with `odoo-superskill skill install`.

1. Detect version:
   * CLI: `odoo-superskill detect --json`
   * Fallback: `python3 scripts/detect_odoo_version.py --json`
2. Scaffold:
   * CLI: `odoo-superskill scaffold --name <module> --title "<Title>" --version <ver> --models <model> --output <dir>`
   * Fallback: `python3 scripts/scaffold_module.py` with the same flags
3. Develop logic (models, views, security, tests).
4. Run validation:
   * CLI: `odoo-superskill check --version <ver> --json`
   * CLI: `odoo-superskill audit --json`
   * Fallback:
     * `python3 scripts/check_anti_patterns.py --version <ver> --json`
     * `python3 scripts/check_acls.py --json`
     * `python3 scripts/check_rules.py --json`
     * `python3 scripts/check_controllers.py --json`
     * `python3 scripts/check_test_coverage.py --json`
     * `python3 scripts/validate_manifest.py --json`
5. Apply auto-fixes:
   * CLI: `odoo-superskill fix <module>`
   * Fallback: `python3 scripts/autofix_linter.py <module>`

## 4. MCP Integrations (If Available)
* **Codegraph**: Use `codegraph_explore` to trace model inheritance (`_inherit`) and field extensions.
* **Engram**: Use `mem_save` to record complex Odoo bug resolutions and `mem_search` to find past conventions.
