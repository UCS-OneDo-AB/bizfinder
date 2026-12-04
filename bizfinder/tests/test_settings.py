"""Tests for Bizfinder settings connection check and record archiving."""

from odoo.addons.bizfinder.tests.common import BizfinderTestCommon
from odoo.tests import tagged


@tagged('post_install', '-at_install')
class TestBizfinderSettings(BizfinderTestCommon):

    def test_search_menu_opens_transient_search_workspace(self):
        """CRM > Bizfinder > Search opens the full-page transient prospecting
        workspace (target='current', /odoo/bizfinder)."""
        menu = self.env.ref('bizfinder.menu_bizfinder_search_wizard')
        action = self.env.ref('bizfinder.action_bizfinder_search')
        self.assertEqual(menu.action, action)
        self.assertEqual(action.res_model, 'bizfinder.search')
        self.assertEqual(action.target, 'current')
        self.assertEqual(action.path, 'bizfinder')
        self.assertTrue(self.env['bizfinder.search']._transient)

    def test_search_form_custom_controller_and_batch_selection(self):
        """The search form wires the custom JS controller and preset cog widget
        and supports cross-page select-all / deselect-all on result lines."""
        view = self.env.ref('bizfinder.view_bizfinder_search_form')
        self.assertIn('js_class="bizfinder_search_form"', view.arch)
        self.assertIn('name="bizfinder_preset_cog"', view.arch)

        wizard = self._run_search()
        wizard.action_select_all()
        self.assertEqual(len(self._selected_lines(wizard)), 3)
        wizard.action_deselect_all()
        self.assertFalse(self._selected_lines(wizard))

    def test_settings_test_connection_validates_and_notifies(self):
        """CRM Settings carries a Test connection button beside Access Token;
        clicking it validates via bizfinder.client and notifies the admin."""
        view = self.env.ref('bizfinder.res_config_settings_view_form_bizfinder')
        self.assertIn('action_bizfinder_test_connection', view.arch)

        called = []

        def fake_validate(_model):
            called.append(True)
            return True

        settings = self.env['res.config.settings'].create({})
        with self.mock_client(validate=fake_validate):
            action = settings.action_bizfinder_test_connection()

        self.assertEqual(called, [True])
        self.assertEqual(action['type'], 'ir.actions.client')
        self.assertEqual(action['tag'], 'display_notification')
        self.assertEqual(action['params']['type'], 'success')

    def test_archive_preset_hides_from_default_search(self):
        preset = self.env['bizfinder.preset'].create({'name': 'Archivable preset'})
        self.assertTrue(preset.active)
        preset.action_archive()
        self.assertFalse(preset.active)
        self.assertNotIn(preset, self.env['bizfinder.preset'].search([]))
        self.assertIn(
            preset,
            self.env['bizfinder.preset'].with_context(active_test=False).search([]),
        )

    def test_archive_company_event_survives_repull(self):
        """Archiving a synced company event hides it from active listings and
        a subsequent monitoring sync skips it instead of tripping the unique
        constraint."""
        monitoring_group = self.env.ref('bizfinder.group_bizfinder_monitoring')
        self.env.ref('sales_team.group_sale_salesman').write({
            'implied_ids': [(4, monitoring_group.id)],
        })
        partner = self.env['res.partner'].create({
            'name': 'Nordfält Bygg AB',
            'is_company': True,
            'company_registry': '556677-8899',
            'bizfinder_monitored': True,
        })
        Event = self.env['bizfinder.company.event']
        status = [self.sample_company_status_rows()[0]]
        with self.mock_client(company_status=status):
            Event.cron_sync_monitoring()
        events = Event.search([('partner_id', '=', partner.id)])
        self.assertEqual(len(events), 2)

        events[0].action_archive()
        self.assertEqual(len(Event.search([('partner_id', '=', partner.id)])), 1)
        self.assertEqual(
            len(Event.with_context(active_test=False).search([('partner_id', '=', partner.id)])),
            2,
        )

        # Re-running the sync with the same events must not duplicate or crash.
        with self.mock_client(company_status=status):
            Event.cron_sync_monitoring()
        self.assertEqual(
            len(Event.with_context(active_test=False).search([('partner_id', '=', partner.id)])),
            2,
        )
