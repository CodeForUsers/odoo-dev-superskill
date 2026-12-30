id,name,model_id,group_id/id,operation,domain
# Odoo 20.0 access file. Rows with a group grant access.
# Rows with an empty group restrict every user and never grant access.
# operation is a subset of crud, for example r, cru, or crud.
#
# Model: {{ model.name }} ({{ model_underscore }})
access_{{ model_underscore }}_user,{{ model.name }}.user,{{ model.name }},{{ module_name }}.group_{{ module_name }}_user,cru,
access_{{ model_underscore }}_manager,{{ model.name }}.manager,{{ model.name }},{{ module_name }}.group_{{ module_name }}_manager,crud,
{{ model_underscore }}_company_rule,{{ model.name }} multi-company,{{ model.name }},,crud,"[('company_id', 'in', company_ids)]"
