from lxml import etree

from odoo import api, fields, models

import logging

_logger = logging.getLogger(__name__)


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def read(self, fields=None, load="_classic_read"):
        res = super().read(fields=fields, load=load)
        return self._currency_account_filter_read_rows(res)

    @api.model
    def search_read(
        self, domain=None, fields=None, offset=0, limit=None, order=None, **read_kwargs
    ):
        res = super().search_read(
            domain,
            fields,
            offset=offset,
            limit=limit,
            order=order,
            **read_kwargs,
        )
        return self._currency_account_filter_read_rows(res)

    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'list':
            self._inject_currency_fields_to_view(arch, 'credit')
            self._inject_currency_fields_to_view(
                arch, 'credit', 'x_subtotal_currency_%'
            )
            self._inject_currency_fields_to_view(
                arch, 'price_unit', 'x_price_unit_currency_%'
            )
        return arch, view

    def _inject_currency_fields_to_view(self, arch, after_fields,
                                        field_pattern='x_amount_currency_%'):
        amount_fields = self.env['ir.model.fields'].sudo().search([
            ('model', '=', self._name),
            ('name', 'like', field_pattern),
        ])
        if not amount_fields:
            return
        if isinstance(after_fields, str):
            after_fields = [after_fields]
        ref_node = None
        for field_name in after_fields:
            ref_nodes = arch.xpath(f"//field[@name='{field_name}']")
            if ref_nodes:
                ref_node = ref_nodes[-1]
                break
        if ref_node is None:
            return
        parent = ref_node.getparent()
        idx = list(parent).index(ref_node)
        offset = 0
        for af in amount_fields:
            currency_id = af.name.rsplit('_', 1)[-1]
            group_xmlid = self._currency_account_group_xmlid(currency_id)
            if af.currency_field:
                currency_el = etree.Element('field')
                currency_el.set('name', af.currency_field)
                currency_el.set('column_invisible', 'True')
                currency_el.set('groups', group_xmlid)
                parent.insert(idx + 1 + offset, currency_el)
                offset += 1
            field_el = etree.Element('field')
            field_el.set('name', af.name)
            field_el.set('optional', 'show')
            field_el.set('groups', group_xmlid)
            parent.insert(idx + 1 + offset, field_el)
            offset += 1

    @api.model
    def _compute_currency_field(self, currency_id):
        date = self.move_id.date or fields.Date.today()
        to_currency = self.env["res.currency"].browse(currency_id)
        total_in_currency = self.currency_id._convert(
            self.price_total, to_currency, self.move_id.company_id, date
        )
        return total_in_currency

    @api.model
    def _compute_price_unit_currency_field(self, currency_id):
        date = self.move_id.date or fields.Date.today()
        to_currency = self.env["res.currency"].browse(currency_id)
        return self.currency_id._convert(
            self.price_unit, to_currency, self.move_id.company_id, date
        )

    @api.model
    def _compute_subtotal_currency_field(self, currency_id):
        date = self.move_id.date or fields.Date.today()
        to_currency = self.env["res.currency"].browse(currency_id)
        return self.currency_id._convert(
            self.price_subtotal, to_currency, self.move_id.company_id, date
        )
