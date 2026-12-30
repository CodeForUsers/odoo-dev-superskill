# Official OCA agent skills

When the official OCA skills are available, load them for the matching task.
They live at [OCA/oca-skills](https://github.com/OCA/oca-skills). This
repository does not vendor those files.

| Skill | Use it for |
|-------|------------|
| `oca-guidelines` | Version-specific Odoo APIs and OCA coding rules for 16.0-20.0. Official OCA skills do not ship 14.0 or 15.0 version files. |
| `oca-web-guidelines` | JavaScript, Owl templates, and CSS |
| `oca-audit-security` | Access control, `sudo()`, controllers, and field access |
| `oca-migrate-addon` | Porting a module between 16.0 and 20.0 |
| `oca-review-pr` | Drafting a review of an OCA pull request |
| `oca-git` | OCA branch, commit, and pull-request workflow |

`odoo-dev-superskill` keeps the multi-version matrix, the `odoo-superskill`
CLI, and the local checkers. After loading an official skill, still run
`odoo-superskill check` and `odoo-superskill audit` on the module.

Version lookup used by those skills, and now by `odoo-superskill detect`:

1. Git branch, when it is named after the series (`20.0` or `20.0-topic`)
2. `__manifest__.py` `version`
3. Ask the user if both are missing

If the branch and the manifest disagree, trust the branch. A migration often
keeps the old series in the manifest until the bump commit.

Facts in this skill that were checked against Odoo source:

- Odoo 20.0 loads access and record rules from `ir.access`, usually
  `security/ir.access.csv`. Odoo 14.0-19.0 still use `ir.model.access.csv`
  and `ir.rule`.
- Odoo 20.0 ships Owl 3 (`addons/web/static/lib/owl/owl.js`) with an Owl 2
  compatibility layer in `addons/web/static/src/owl2/`.
- Odoo 20.0 icons use Material Symbols.
- `BaseCommon` exists from 16.0. On 20.0 it runs tests as a plain internal
  user unless the class sets `_test_user_groups`.
