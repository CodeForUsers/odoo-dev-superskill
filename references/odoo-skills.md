# Official Odoo agent skills

When the official Odoo skills are available, load them for the matching task.
They live in [odoo/odoo](https://github.com/odoo/odoo) under `skills/` on the
20.0 branch. Install the six skills together: they reference each other.
This repository does not vendor those files.

| Skill | Use it for |
|-------|------------|
| `odoo-guidelines` | Addon house rules outside `static/`: manifest, ORM, fields, XML, tests |
| `odoo-web-guidelines` | JavaScript, Owl templates, and SCSS under `static/` |
| `odoo-security` | Access rows, `sudo()`, SQL, routes, `eval`, `pickle`, and file access |
| `odoo-review` | Map each changed file, run the house-rules pass, then the merits pass |
| `odoo-git` | Commit messages, target branch, and pull-request hygiene on Odoo repos |
| `odoo-stable-policy` | What a change may do on a released version versus master |

`odoo-dev-superskill` keeps the 14.0-19.0 matrix, the `odoo-superskill` CLI,
and the local checkers. After loading an official skill, still run
`odoo-superskill check` and `odoo-superskill audit` on the module.

Facts in this skill that were checked against Odoo source:

- Odoo 20.0 route types are `http`, `jsonrpc`, and `json2`. `type='json'` is a
  deprecated alias of `jsonrpc` since 19.0.
- On 20.0, `auth='bearer'` requires `bearer_scope`. That assert is not present
  on 18.0 or 19.0.
- `t-raw` compiles on 14.0 and is deprecated from 15.0. It is gone from the 20.0 QWeb compiler. On 14.0, render text with `t-esc`. From 15.0, render with `t-out`.
- `models.Constraint` replaces `_sql_constraints` from 19.0: the old attribute
  logs a warning and is not applied.
- `env.execute_query(SQL(...))` exists from 18.0.
- `BaseCommon` exists from 16.0 at `odoo.addons.base.tests.common`.
- `make_jsonrpc_request` exists from 17.0. `mock_datetime_and_now` is present
  on 20.0 and is absent from 16.0-19.0.
- `odoo.tools.file_open` exists from 14.0. On 14.0 the signature still includes `subdir='addons'`.
- `Command` helpers exist from 15.0. Odoo 14.0 writes x2many values with tuples such as `(0, 0, vals)`.
- `base.group_everyone` exists on 20.0. Portal and public groups exist from
  14.0.
- `@api.private` exists on 19.0 and 20.0.
- `search_fetch` exists from 17.0.
