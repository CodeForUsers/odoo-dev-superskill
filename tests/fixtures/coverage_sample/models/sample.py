from odoo import fields, models


class CoverageSample(models.Model):
    _name = "coverage.sample"
    _description = "Coverage Sample"

    name = fields.Char(required=True)
