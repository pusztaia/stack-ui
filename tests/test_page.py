import re
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from tests.support import Base, fresh_server
from stack_ui import server as srv


class PageTest(Base):
    def setUp(self):
        super().setUp()
        self.ui = fresh_server()
        self.ui.Config.password_hash = ''
        server = ThreadingHTTPServer(('127.0.0.1', 0), self.ui.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_address[1]}'

    def test_the_page_names_the_running_version(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        self.assertIn(f'<title>Stack UI {srv.__version__}</title>', page)
        self.assertIn(f'>v{srv.__version__}</div>', page)
        self.assertNotIn('__VERSION__', page)

    def test_no_restart_for_a_protected_container_and_unused_manifests_are_named(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        self.assertIn('s.protected || c.protected', page)
        self.assertIn('Not listed', page)

    def test_a_protected_stack_offers_no_restart_of_its_containers(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        self.assertIn('${s.protected || c.protected ? \'\' : `<button class="small" data-act="restart"', page)

    def test_the_logs_page_follows_the_log_instead_of_polling(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('lg-follow', 'lg-pause', 'lg-dl', 'lg-clear', 'lg-latest', 'logs/stream', 'stopLogStream', 'LOG_MAX'):
            self.assertIn(name, page)
        self.assertNotIn('Every 5 s', page)
        self.assertNotIn('LOG_TIMER', page)

    def test_a_bar_shows_the_running_operation_with_cancel(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('id="opbar"', 'op-cancel', 'pollOperation', 'showCancelOperation', '/api/operation/cancel',
                     'since: op.since'):
            self.assertIn(name, page)

    def test_the_images_page_has_tick_boxes_instead_of_a_clean_up_button(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('data-img-sel', 'data-img-all', 'img-selbar', 'img-untagged', 'showImagesRemove'):
            self.assertIn(name, page)
        self.assertNotIn('id="img-clean"', page)

    def test_the_deploy_dialog_shows_the_preflight_errors_and_warnings(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('p.errors?.length', 'p.warnings?.length', 'warn-note'):
            self.assertIn(name, page)
        # an error leaves no way to go on: the dialog returns before the deploy button is built
        start = page.index('async function startDeploy')
        self.assertLess(page.index('p.errors?.length', start), page.index("id=\"pull\"", start))

    def test_the_health_page_and_the_chips_in_the_stacks_header(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('data-nav="health"', "['health', 'Health']", 'function viewHealth', 'function renderHealth',
                     '/api/health', 'function healthChips', 'let HEALTH'):
            self.assertIn(name, page)
        # the numbers come with the resources reading, and the page is redrawn when they arrive
        self.assertIn("ROUTE.view === 'health'", page)
        # the host's line sits above every view (not in the Stacks view only) and reads the light /api/host
        self.assertIn('<div class="hostline" id="hostbar"></div>', page)
        self.assertNotIn('id="hostline"', page)
        self.assertIn("api('/api/host')", page)

    def test_the_power_row_and_the_power_chip(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('h.power', 'function powerLines', 'Under-voltage', 'throttled'):
            self.assertIn(name, page)

    def test_the_rollback_button_dialog_and_the_kept_images_tag(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('data-act="rollback"', 'function showRollback', '/rollback/discard', 'id="rb-go"', 'rb-discard',
                     'rb-open', 'r.rollback', 'keptFor', 'Kept for rollback', 's.rollback'):
            self.assertIn(name, page)

    def test_an_image_kept_for_a_rollback_can_be_removed_and_the_stack_says_its_rollback_is_not_possible(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('dropRollback', 'r.rollbackLost', 'can no longer be rolled back', 's.rollbackBlocked',
                     'Rollback not possible', "'Remove (kept for rollback)…'"):
            self.assertIn(name, page, name)
        self.assertNotIn("disabled: Boolean(img.usedBy.length || img.keptFor.length)", page)

    def test_the_scheduled_check_the_switch_and_the_alert_bar(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('id="alertbar"', 'function renderAlerts', '/api/schedule/ack', '/api/schedule/run',
                     'Scheduled check', 'id="sch-time"', 'id="sch-on"', 'id="sch-run"', 'function loadSchedule',
                     'id="auto-sel"', '/auto', 's.autoNote', 'Automatic update', 'scheduleRunning',
                     'rolled back', 'needs you'):
            self.assertIn(name, page, name)

    def test_the_filter_and_the_bulk_switch_of_the_automatic_update(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('sel-auto-on', 'sel-auto-off', "['auto', 'Automatic update'", '/api/stacks/auto', 'function autoSelected'):
            self.assertIn(name, page, name)

    def test_the_clean_up_switch_is_on_the_settings_page(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('id="sch-clean"', 'cleanup:', 'sc.cleanup'):
            self.assertIn(name, page, name)

    def test_dismiss_sends_the_alerts_it_showed(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        self.assertIn('alerts: ALERTS.map((a) => ({ stack: a.stack, at: a.at }))', page)

    def test_long_values_stay_in_their_table_cells(self):
        """A tag in a table is cut at its cell with an ellipsis (the whole text in its title), ports wrap, and the
        stacks list's phone layout names only its own cells (the Containers table has a c-name cell too: a named
        area it lacks collapsed its grid, the image column was 0 px wide)."""
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        self.assertIn('.table .tag { max-width: 100%; overflow: hidden; text-overflow: ellipsis;', page)
        self.assertIn('.ports { display: flex; flex-wrap: wrap;', page)
        self.assertIn('.stacks .c-name { grid-area: name; }', page)
        self.assertNotRegex(page, r'\n\s*\.c-(sel|state|name|cont|drift|img|act|mem) \{ grid-area')
        self.assertIn('title="${esc(c.stack)}"', page)

    def test_a_health_tag_is_never_cut(self):
        """"unhealthy" is the state that matters most: a long container name wraps instead of cutting its tag."""
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        rule = re.search(r'\.table \.tag\.hl \{([^}]*)\}', page)
        self.assertIsNotNone(rule, 'no rule that keeps a health tag whole')
        for want in ('flex-shrink: 0', 'max-width: none', 'overflow: visible'):
            self.assertIn(want, rule.group(1))

    def test_on_a_phone_the_stack_name_has_the_rows_width(self):
        """Under 900 px (a tablet and a phone) the actions go under the name (beside it they left the name a few
        letters a line), and the compose file's name stays on one line (it broke inside the word: "compose.y / aml")."""
        css = (srv.HERE / 'page.html').read_text(encoding='utf-8')
        phone = css[css.index('@media (max-width: 900px)'):]
        areas = re.search(r'\.stacks \.tr \{[^}]*grid-template-areas:([^;]*);', phone).group(1)
        rows = re.findall(r'"([^"]*)"', areas)
        self.assertEqual(rows[:2], ['sel state name name', 'sel state act act'])
        files = re.search(r'\.stacks \.files \{([^}]*)\}', css)
        self.assertIsNotNone(files, 'no rule for the file name in the stacks list')
        for want in ('white-space: nowrap', 'overflow: hidden', 'text-overflow: ellipsis'):
            self.assertIn(want, files.group(1))

    def test_the_light_theme_state_tags_are_readable(self):
        """WCAG AA: small text needs 4.5:1, the tag's text on its own tinted background over the white panel."""
        css = (srv.HERE / 'page.html').read_text(encoding='utf-8')
        light = re.search(r':root\[data-theme="light"\] \{([^}]*)\}', css).group(1)
        var = dict(re.findall(r'--([a-z-]+):\s*([^;]+);', light))

        def rgb(text):
            return [int(text.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]

        def lum(c):
            c = [x / 255 for x in c]
            c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
            return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

        panel = rgb(var['panel'])
        for name in ('ok', 'warn', 'bad', 'idle'):
            fg = rgb(var[name])
            r, g, b, a = re.match(r'rgba\((\d+), (\d+), (\d+), ([.\d]+)\)', var[f'{name}-soft']).groups()
            bg = [float(a) * int(x) + (1 - float(a)) * y for x, y in zip((r, g, b), panel, strict=True)]
            hi, lo = sorted((lum(fg), lum(bg)), reverse=True)
            self.assertGreaterEqual((hi + 0.05) / (lo + 0.05), 4.5, name)

    def test_a_failed_image_check_names_the_stack_and_the_reason(self):
        """The toast names each stack whose registry could not be asked and why; the stack's Summary shows the reason
        as text (a badge's hover title cannot be read on a phone)."""
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('function checkFailures', 'checkFailures(UPDATES.stacks)', '<dt>Why the check failed</dt>', 'id="upd-why"'):
            self.assertIn(name, page, name)
        self.assertNotIn('hover its badge for the reason', page)

    def test_memory_near_the_limit_is_warned_about(self):
        """A container whose readings show it at or above 90 % of its memory limit for 30 s (a spike is not enough; the
        page reads twice right after it opens) gets a yellow chip in the header and a row on the Health page, before
        the kernel kills it."""
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('function limits', 'function trackNear', 'function nearLimit', 'trackNear();',
                     'L.nearHoldSeconds * 1000', 'r.mem / r.limit >= L.nearLimit', 'Memory near limit', "rows.push(['Memory near limit'"):
            self.assertIn(name, page, name)
        # counted once per reading, right where a new reading arrives
        start = page.index('async function loadResources')
        self.assertLess(page.index('trackNear();', start), page.index('refreshResourceCells();', start))

    def test_the_waits_show_the_progress(self):
        """Update / Create, the bulk update, Roll back and Pull show the running change's progress while they wait (and
        ask for it every second then); the bar on top of every page shows it too."""
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('function progressHtml', 'async function watchProgress', 'setInterval(pollOperation, 1000)',
                     "querySelectorAll('[data-progress]')", 'class="op-progress"', '.progress.busy'):
            self.assertIn(name, page, name)
        self.assertEqual(page.count('await watchProgress(api('), 4)

    def test_the_backup_panel(self):
        with urllib.request.urlopen(self.base + '/', timeout=10) as r:
            page = r.read().decode('utf-8')
        for name in ('<h2>Backup</h2>', 'function loadBackup', 'id="bk-download"', 'id="bk-save"', "'/api/backup'",
                     "'/api/backup/download'", "'/api/backup/save'", 'STACK_UI_BACKUP_DIR', 'URL.createObjectURL'):
            self.assertIn(name, page, name)


class LinksPageTest(Base):
    def test_removing_an_added_link_asks_first(self):
        page = (Path(__file__).resolve().parent.parent / 'stack_ui' / 'page.html').read_text(encoding='utf-8')
        start = page.index("body.querySelectorAll('[data-ln-rm]')")
        self.assertIn('openDialog(', page[start:start + 800])


    def test_the_stack_panels_stand_side_by_side(self):
        page = (Path(__file__).resolve().parent.parent / 'stack_ui' / 'page.html').read_text(encoding='utf-8')
        body = page[page.index('  #ln-body {'):]
        self.assertIn('columns:', body[:body.index('}')])               # as many columns as fit, one on a phone
        panel = page[page.index('  #ln-body > .panel {'):]
        self.assertIn('break-inside: avoid', panel[:panel.index('}')])  # a stack is never cut between two columns


class LayoutTest(Base):
    """The layout fixes of the UI review: every view and control reachable on a short window, a tablet and a phone."""
    def setUp(self):
        super().setUp()
        self.page = (Path(__file__).resolve().parent.parent / 'stack_ui' / 'page.html').read_text(encoding='utf-8')

    def css(self, selector):
        """The declarations of the first rule that starts with this selector."""
        start = self.page.index('\n  ' + selector + ' {') if ('\n  ' + selector + ' {') in self.page else self.page.index('    ' + selector + ' {')
        return self.page[start:self.page.index('}', start)]

    def test_a_short_window_scrolls_the_side_menu(self):
        self.assertIn('overflow-y: auto', self.css('.side'))   # else Settings, the theme and sign-out fall below the window
        # a scroll bar took 10 px of the 76 px menu and cut its words ("ontainers"); the wheel, a finger and Tab still scroll it
        self.assertIn('scrollbar-width: none', self.css('.side'))
        self.assertIn('4.75rem', self.css('.app'))   # the menu grows with the browser's text size

    def nav_media(self):
        nav = self.page[self.page.index('@media (max-width: 760px), (max-height: 500px)'):]
        return nav[:nav.index('\n  }')]

    def test_a_phone_has_a_tab_bar_at_the_bottom_with_more(self):
        # a row of 12 at the top showed 3.5 of them; Settings and Theme were off the screen (and in landscape below it)
        nav = self.nav_media()
        for want in ('position: fixed', 'bottom: 0', 'env(safe-area-inset-bottom)'):
            self.assertIn(want, nav)
        self.assertIn('id="nav-more"', self.page)
        self.assertIn('class="nav-more-list"', self.page)
        primary = self.page[self.page.index('<nav class="side"'):self.page.index('class="nav-more-list"')]
        for view in ('stacks', 'links', 'containers', 'health'):
            self.assertIn(f'data-nav="{view}"', primary)
        self.assertNotIn('data-nav="settings"', primary)

    def test_the_stacks_actions_stay_in_sight(self):
        self.assertIn('.stacks .c-act, .stacks .th > :last-child { position: sticky; right: 0;', self.page)

    def test_a_stacks_containers_become_cards_before_they_overflow(self):
        mid = self.page[self.page.index('@media (max-width: 1000px)'):]
        mid = mid[:mid.index('\n  }')]
        self.assertIn('.conts .tr { grid-template-columns: minmax(0, 1fr) auto', mid)
        self.assertIn(".k-cpu::before { content: 'CPU '", mid)

    def test_cards_and_panels_have_the_larger_radius(self):
        self.assertIn('--r: 8px', self.page)
        self.assertIn('var(--r-lg)', self.css('.panel'))
        self.assertIn('var(--r-lg)', self.css('.table'))

    def test_stack_names_and_headings_are_set_in_the_sans_serif(self):
        self.assertIn('var(--sans)', self.css('.name'))
        self.assertIn('var(--sans)', self.css('.tr.th'))
        self.assertNotIn('uppercase', self.css('.tr.th'))
        self.assertNotIn('uppercase', self.css('.panel h2'))

    def test_a_new_view_takes_the_focus_to_its_heading(self):
        hc = self.page[self.page.index("window.addEventListener('hashchange'"):]
        hc = hc[:hc.index('\n});')]
        self.assertIn('swapView()', hc)
        swap = self.page[self.page.index('function swapView'):][:400]
        for want in ('focusHeading()', 'startViewTransition', 'prefers-reduced-motion'):
            self.assertIn(want, swap)

    def test_ctrl_k_opens_the_command_palette(self):
        self.assertIn('<dialog id="palette"', self.page)
        self.assertIn("e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey)", self.page)

    def test_the_stacks_summary_is_tiles(self):
        self.assertIn('class="chips tiles" id="chips"', self.page)

    def block(self, media):
        text = self.page[self.page.index(media):]
        return text[:text.index('\n  }')]

    def test_the_containers_table_is_cards_before_its_buttons_leave_the_screen(self):
        self.assertIn('.ctab .tr { grid-template-columns: minmax(0, 1fr)', self.block('@media (max-width: 1000px)'))

    def test_the_editor_does_not_wrap_yaml_lines(self):
        self.assertEqual(self.page.count('wrap="off"'), 2)

    def test_a_container_row_has_two_buttons_and_a_menu(self):
        self.assertIn('data-cm=', self.page)
        self.assertNotIn("btn('details', 'Details')", self.page)

    def test_go_to_can_be_opened_without_a_keyboard(self):
        self.assertIn('id="go-to"', self.page)

    def test_empty_views_offer_the_next_step(self):
        for want in ('emptyState(', 'data-press="img-pull"', 'data-press="ln-add"'):
            self.assertIn(want, self.page)

    def test_the_schedule_uses_switches(self):
        for name in ('sch-on', 'sch-clean'):
            self.assertIn(f'type="checkbox" role="switch" class="switch" id="{name}"', self.page)

    def test_the_log_box_is_tall_even_when_it_has_no_line(self):
        self.assertIn('min-height', self.css('pre.logs'))

    def test_the_side_menu_is_grouped(self):
        self.assertEqual(self.page.count('<hr class="nav-sep">'), 2)

    def test_a_healthy_row_has_no_coloured_edge(self):
        self.assertNotIn('.tr:has(.s-run), .tr:has(.d-ok)', self.page)

    def test_the_menu_can_be_skipped_with_the_keyboard(self):
        self.assertIn('id="skip"', self.page)

    def test_view_subtitles_are_one_short_sentence(self):
        import re
        for sub in re.findall(r'<p class="sub">([^$<]*(?:<(?!/p>)[^<]*)*)</p>', self.page):
            self.assertLess(len(re.sub(r'<[^>]+>', '', sub)), 90, sub)

    def test_the_stacks_list_becomes_cards_on_a_tablet(self):
        tablet = self.page[self.page.index('@media (max-width: 900px)'):]
        tablet = tablet[:tablet.index('\n  }')]
        self.assertIn('.stacks .th { display: none; }', tablet)
        self.assertIn('.stacks .tr { grid-template-columns', tablet)

    def test_icon_buttons_are_big_enough_for_a_finger(self):
        touch = self.page[self.page.index('@media (pointer: coarse)'):]
        self.assertIn('min-width: 44px; min-height: 44px', touch[:touch.index('\n  }')])

    def test_the_last_column_of_a_wide_table_gives_way_on_a_narrow_window(self):
        # at 1024 px the fixed action columns (350 px, 170 px) pushed Details, Remove and Restart out of sight
        self.assertIn('minmax(170px, 350px)', self.css('.ctab .tr'))
        self.assertIn('minmax(90px, 170px)', self.css('.conts .tr'))

    def test_the_stacks_restart_says_it_is_the_whole_stack(self):
        # next to each container's own Restart on the same page; "all", not "stack": on a phone the longer word
        # pushed the More button to a line of its own
        self.assertIn('<span>Restart all</span>', self.page)

    def test_a_containers_numbers_on_a_card_say_what_they_are(self):
        mid = self.page[self.page.index('@media (max-width: 1000px)'):]
        mid = mid[:mid.index('\n  }')]
        self.assertIn(".k-cpu::before { content: 'CPU '", mid)
        self.assertIn(".k-mem::before { content: 'Memory '", mid)

    def test_the_stack_tabs_fit_a_phone(self):
        self.assertIn("diff: 'Compare' }", self.page)

    def test_a_stack_cards_checkbox_and_icon_stand_next_to_its_name(self):
        tablet = self.page[self.page.index('@media (max-width: 900px)'):]
        self.assertIn('.stacks .c-sel, .stacks .c-state { align-self: start; }', tablet[:tablet.index('\n  }')])

    def test_the_tab_bar_never_shows_a_vertical_scroll_bar(self):
        self.assertIn('overflow-y: hidden', self.css('.tabs'))

    def test_the_file_pickers_button_looks_like_the_pages_buttons(self):
        self.assertIn('::file-selector-button', self.page)

    def test_the_reload_button_is_the_last_of_the_stacks_head(self):
        # on every other view it is the rightmost of the head's buttons
        head = self.page[self.page.index('function viewStacks'):]
        head = head[:head.index('</div>\n    </div>')]
        self.assertGreater(head.index('id="reload"'), head.index('id="check-updates"'))

    def test_the_resources_view_does_not_say_nothing_runs_when_podman_did_not_answer(self):
        self.assertIn('No numbers from Podman', self.page)
        self.assertIn('.sr {', self.page)   # the visually hidden words of the host line

    def style(self):
        return self.page[self.page.index('<style>'):self.page.index('</style>')]

    def test_the_theme_is_set_before_the_page_is_drawn(self):
        # set at the end of the script, a saved light theme flashed dark first
        boot = self.page.index('<script id="theme-boot"')
        self.assertLess(boot, self.page.index('<style>'))
        script = self.page[boot:self.page.index('</script>', boot)]
        self.assertIn("localStorage.getItem('stack-ui-theme')", script)
        # nothing saved yet: the system's choice
        self.assertIn("matchMedia('(prefers-color-scheme: light)')", script)

    def test_font_sizes_follow_the_browsers_text_size(self):
        style = self.style()
        self.assertEqual(re.findall(r'font(?:-size)?:[^;]*\b\d+(?:\.\d+)?px', style), [])
        sizes = set(re.findall(r'--fs-[a-z0-9]+:\s*([^;]+);', style))
        self.assertTrue(sizes and all(s.endswith('rem') for s in sizes), sizes)
        self.assertLessEqual(len(sizes), 7)   # a scale, not every size its own

    def test_a_4k_screen_gets_the_page_scaled_up(self):
        page = (Path(__file__).resolve().parents[1] / 'stack_ui' / 'page.html').read_text(encoding='utf-8')
        style = page.split('<style>')[1].split('</style>')[0]
        self.assertIn('@media (min-width: 2200px) and (min-height: 1000px) { :root { --z: 1.25; zoom: var(--z);', style)
        # zoom scales vh too: every height of the screen is divided back, or the page overflows it
        self.assertEqual(re.findall(r'(?<!calc\()\b\d+d?vh\b', style), [])
        self.assertIn('innerWidth / z', page)   # the menu is placed in the zoomed page's own pixels
        # measured, not assumed: browsers differ in whether getBoundingClientRect has the zoom in it
        self.assertIn('m.getBoundingClientRect().width / m.offsetWidth', page)
        from stack_ui import server
        self.assertIn('@media (min-width:2200px) and (min-height:1000px){:root{--z:1.25;zoom:var(--z)}}', server.LOGIN_PAGE)

    def test_what_the_page_says_about_the_password_is_true(self):
        page = (Path(__file__).resolve().parents[1] / 'stack_ui' / 'page.html').read_text(encoding='utf-8')
        self.assertNotIn("Not in it: the stacks' folders, the password,", page)
        self.assertIn('a password changed here and the two-step key', page)
        self.assertIn('An API token keeps working after a password change', page)

    def test_dialogs_confirmations_keyboard_and_screen_reader_support(self):
        for text in (
                "$('dlg').addEventListener('keydown'",                  # Enter submits a dialog
                'id="del-name" autocomplete="off" autocapitalize="none"',
                "act === 'restart' || act === 'remove'",                 # Containers view asks first
                'id="do-cancel-all"', 'id="do-restore"',
                'scroll-padding-bottom', 'safe-area-inset-right',
                'id="toasts" aria-live="polite"', 'class="banner" role="alert"',
                'aria-labelledby="dlg-title"', 'aria-activedescendant', "'ArrowDown', 'ArrowUp', 'Home', 'End'"):
            self.assertIn(text, self.page)
