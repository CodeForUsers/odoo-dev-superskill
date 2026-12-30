// Odoo UI Tour Template — Odoo 14.0-20.0
// Replace all {{ placeholders }} with actual values.
//
// USAGE:
// 1. Place the tour file under the module static tree.
// 2. Load it into web.assets_tests:
//    - Odoo 14.0: inherit web.assets_tests in XML and add a <script> tag.
//    - Odoo 15.0-20.0: add the file to the manifest "assets" key.
// 3. Trigger it from Python (see test_tour_python.py.tpl)
//
// JavaScript style:
// - Odoo 14.0-16.0: odoo.define + tour.register
// - Odoo 17.0-20.0: /** @odoo-module **/ and registry.category("web_tour.tours")
//
// Odoo 14.0 asset XML:
// <template id="assets_tests" inherit_id="web.assets_tests">
//     <xpath expr="." position="inside">
//         <script type="text/javascript"
//                 src="/{{ module_name }}/static/tests/tours/{{ tour_name }}.js"/>
//     </xpath>
// </template>
//
// Odoo 15.0-20.0 manifest:
// "assets": {
//     "web.assets_tests": [
//         "{{ module_name }}/static/tests/tours/{{ tour_name }}.js"
//     ]
// }

// ---------------------------------------------------------------------------
// Odoo 14.0-16.0
// ---------------------------------------------------------------------------
// odoo.define('{{ module_name }}.tour_{{ tour_name }}', function (require) {
//     'use strict';
//     var tour = require('web_tour.tour');
//     tour.register('{{ tour_name }}', {
//         test: true,
//         url: '/web',
//     }, [
//         {
//             content: 'Open the {{ Module Name }} app',
//             trigger: '.o_app[data-menu-xmlid="{{ module_name }}.menu_root"]',
//         },
//     ]);
// });

// ---------------------------------------------------------------------------
// Odoo 17.0-20.0
// ---------------------------------------------------------------------------
/** @odoo-module **/

import { registry } from "@web/core/registry";

registry.category("web_tour.tours").add('{{ tour_name }}', {
    url: '/web',
    // test: true prevents the tour from being run automatically by regular users
    test: true,
    steps: () => [
        // 1. Open the App Menu
        {
            trigger: '.o_app[data-menu-xmlid="{{ module_name }}.menu_root"]',
            content: 'Open the {{ Module Name }} app',
            run: 'click',
        },
        // 2. Click the Create Button in the list view
        {
            trigger: '.o_list_button_add',
            content: 'Click the create button',
            run: 'click',
        },
        // 3. Fill in a field (Form View)
        {
            trigger: 'div[name="name"] input',
            content: 'Insert a name',
            run: 'text My Test Record',
        },
        // 4. Save the record
        {
            trigger: '.o_form_button_save',
            content: 'Save the record',
            run: 'click',
        },
        // 5. Verify the state changed or an element exists
        {
            trigger: '.o_statusbar_status .o_arrow_button.btn-primary:contains("Draft")',
            content: 'Verify the state is draft',
            isCheck: true, // Just verify, don't interact
        },
    ]
});
