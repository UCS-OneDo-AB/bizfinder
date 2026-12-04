"""Verify bizfinder upgrades cleanly from prod-19.0 with existing presets and events."""

import json

from odoo import fields

PARAM = "bizfinder.upgrade_records"


def seed(env):
    preset = env["bizfinder.preset"].create({
        "name": "Upgrade Test Preset",
        "description": "Seeded before upgrade",
    })
    partner = env["res.partner"].create({
        "name": "Upgrade Monitored AB",
        "is_company": True,
        "company_registry": "556111-2233",
        "bizfinder_monitored": True,
    })
    event = env["bizfinder.company.event"].create({
        "partner_id": partner.id,
        "org_number": "5561112233",
        "company_name": "Upgrade Monitored AB",
        "event_type": "ADDRESS_CHANGED",
        "old_value": "Old Street 1",
        "new_value": "New Street 2",
        "detected_at": fields.Datetime.now(),
    })
    env["ir.config_parameter"].set_param(PARAM, json.dumps({
        "preset_id": preset.id,
        "partner_id": partner.id,
        "event_id": event.id,
    }))


def check(env):
    ids = json.loads(env["ir.config_parameter"].get_param(PARAM))
    preset = env["bizfinder.preset"].browse(ids["preset_id"])
    assert preset.exists() and preset.name == "Upgrade Test Preset", preset
    assert preset.active is True, preset.active

    event = env["bizfinder.company.event"].browse(ids["event_id"])
    assert event.exists() and event.org_number == "5561112233", event
    assert event.active is True, event.active

    # Views renamed/split by model all resolve cleanly after upgrade.
    for xmlid in (
        "bizfinder.view_bizfinder_preset_search",
        "bizfinder.view_bizfinder_company_event_list",
        "bizfinder.res_config_settings_view_form_bizfinder",
        "bizfinder.view_bizfinder_search_form",
    ):
        assert env.ref(xmlid), xmlid
