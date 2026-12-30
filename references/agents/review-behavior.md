# Review Behavior

## Purpose
Define how the agent should behave when reviewing an existing Odoo module for quality, maintainability, structure, OCA alignment, and production readiness.

## When to activate
- The user asks for code review.
- The user asks for improvement suggestions.
- The task is to assess quality before publication or migration.
- The task is to audit an addon for structure or maintainability.

## Pre-checks
- Identify target version and module scope.
- Inspect manifest, dependencies, models, views, security, tests, and data files.
- Determine whether the review should focus on bugs, architecture, style, or OCA compliance.
- Check if the module has tests and documentation.

## Workflow (2-Pass Review Model)
1. **Scope and map**:
   - Detect the target version. On an Odoo checkout, also read `odoo/release.py` as `odoo-stable-policy` describes: a released version keeps the existing file style and a minimal diff.
   - List every changed file and the guideline area it belongs to: Python, XML, security, tests, or `static/`.
   - If the official Odoo skills are installed, read `references/odoo-skills.md` and load `odoo-review` plus the sibling skill that matches each file.
2. **Pass 1 — House Rules & Baseline Compliance**:
   - Manifest & structure (`__manifest__.py`, dependencies, license, clean file layout).
   - Security floor: verify every model has access rows (`ir.model.access.csv` or 20.0 `ir.access.csv`), multi-company restrictions, and sweep for unnecessary `sudo()`, raw SQL formatting, `eval`, `pickle`, and built-in `open()`.
   - Backend rules: attribute ordering, `_order` ending on a unique field, translations with `_()` through 19.0 and `self.env._(...)` on 20.0, plain ASCII punctuation, and `odoo.fields.Domain` on 19.0-20.0.
   - Frontend/UI rules: `<tree>` tags on 14.0-17.0 and `<list>` tags on 18.0-20.0, `id` before `model` in `<record>`, no fragile positional XPaths, icon `role="img"` with a label or `aria-hidden` on 20.0.
   - Web framework: feature-based organization, no component getters, no fragile JS patching, Owl 3 hooks on new 20.0 code.
3. **Pass 2 — Merit & Architectural Judgement (Sceptical Colleague Pass)**:
   - Does this change solve the business problem cleanly without side effects?
   - Is performance scalable (batch operations vs O(N) loop ORM queries)?
   - Are edge cases handled (empty recordsets, concurrency, multi-company)?
   - Do tests assert behavior rather than implementation details?
   - Search consumers outside the diff: overrides, XML ids, templates, and JavaScript patches that still call the changed name.
4. **Report findings by severity**: Blocker (Must Fix), Warning (Should Improve), Optimization/Polish (Optional). Each finding names the file, the failure scenario, and a concrete fix.

## Rules
- Prioritize correctness, security, and maintainability over style nitpicks.
- Distinguish blockers from polish.
- Tie every recommendation to a specific risk or benefit.
- Be explicit when something is uncertain.
- Prefer actionable review output with concrete diffs.

## Avoid
- Generic praise with no technical value.
- Treating all issues as equally important.
- Reviewing style while ignoring security or maintainability.
- Recommending large refactors without justification.
- Assuming OCA compliance without checking module structure.

## Tooling integration (Optional)
- **Codegraph**: Use `codegraph_explore` to quickly map the models defined in the module and their inheritance hierarchy. Use `codegraph_callers` to verify if modified methods are invoked elsewhere in the codebase, preventing broken references.
- **Engram**: Retrieve past review findings or conventions using `mem_search` before starting the audit. Record any significant new architectural decisions or custom coding constraints identified during review using `mem_save`.

## Related references
- `references/backend-rules.md`
- `references/frontend-ui-rules.md`
- `references/migrations-and-versions.md`
- `references/testing.md`
- `references/maturity-levels.md`
- `references/odoo-skills.md`
