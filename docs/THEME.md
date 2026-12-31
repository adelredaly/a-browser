# A Browser: the black theme and its tokens

The identity is the mark: a white A on black (`browser/branding/a-browser`). So the interface is black, the text is
the mark's white, and there is exactly one accent: that same white, used only where something is chosen, focused or
active. Nothing else carries a hue, and every surface is a step on one black ramp, so no grey reads as muddy.

Every color is written once, in
`browser/components/a-browser-settings/content/a-browser-tokens.css`. The chrome imports it, A Browser's own pages
import it, and so do the stock Firefox pages A Browser keeps (`about:preferences`, `about:addons`, the Library and
dialogs). A page that hardcodes a color is a bug.

## The tokens

Dark is the default. Light is the same set with the values inverted (see the `[a-browser-light]` block).

| Token | Dark | Light | Where it is used |
| --- | --- | --- | --- |
| `--ab-void` | `#000000` | `#e9e9ec` | the window frame: the gaps around the page card, the tab strip base, `--tabpanel-background-color`, the new tab page's background, the settings page's background |
| `--ab-chrome` | `#050506` | `#f7f7f8` | the toolbar row: `#navigator-toolbox`, `#nav-bar`, `--toolbar-bgcolor`, `--toolbox-background-color` |
| `--ab-surface` | `#0a0a0c` | `#ffffff` | the sidebar, the page card, panel bodies, `--sidebar-background-color`, `--background-color-box`, the Library's window background |
| `--ab-surface-2` | `#141417` | `#ffffff` | lifted surfaces: menus and popups (`--panel-background-color`, `--arrowpanel-background`), the address bar field, the find bar, the download panel, the settings cards, `--background-color-box-info` |
| `--ab-surface-3` | `#1e1e23` | `#f0f0f3` | hover and selected rows, the settings page's icon tiles, the drag ghost |
| `--ab-line` | `rgba(255,255,255,0.08)` | `rgba(0,0,0,0.10)` | every hairline: `--border-color`, `--panel-border-color`, `--panel-separator-color`, `--chrome-content-separator-color`, card outlines |
| `--ab-line-strong` | `rgba(255,255,255,0.16)` | `rgba(0,0,0,0.20)` | the line that must be seen: `--border-color-interactive`, input borders, the new tab page's search field |
| `--ab-fill` | `rgba(255,255,255,0.06)` | `rgba(0,0,0,0.05)` | quiet fills: toolbar buttons at rest, fields, chips, `--urlbar-box-bgcolor` |
| `--ab-fill-hover` | `rgba(255,255,255,0.10)` | `rgba(0,0,0,0.08)` | hover on a fill |
| `--ab-fill-active` | `rgba(255,255,255,0.16)` | `rgba(0,0,0,0.13)` | the selected row, the open menu item, `--urlbarview-background-color-selected` |
| `--ab-text` | `#f7f7f8` | `#111113` | all text and icons: `--toolbar-color`, `--panel-color`, `--text-color` |
| `--ab-text-2` | `#a7a7af` | `#55555e` | secondary text, placeholders, the sidebar's resting tab titles |
| `--ab-text-3` | `#80808a` | `#6e6e77` | disabled and quiet labels only |
| `--ab-accent` | `#ffffff` | `#111113` | the one accent: focus rings (`--focus-outline-color`), the selected space, the primary button, the active tab mark, the check marks |
| `--ab-accent-soft` | `rgba(255,255,255,0.12)` | `rgba(0,0,0,0.10)` | the accent as a tint behind the thing that is chosen |
| `--ab-accent-ink` | `#000000` | `#ffffff` | text and glyphs drawn on the accent |
| `--ab-danger` | `#ff6b6b` | `#c0392b` | destructive actions only |
| `--ab-danger-soft` | `rgba(255,107,107,0.16)` | `rgba(192,57,43,0.14)` | the destructive action's hover |
| `--ab-ink-rgb` | `255 255 255` | `0 0 0` | white (or black) as an rgb() triplet, for `rgb(var(--a-browser-ink) / .08)` |

Contrast on `--ab-surface` (`#0a0a0c`): `--ab-text` 18.5:1, `--ab-text-2` 8.3:1, `--ab-text-3` 5.1:1 (WCAG AA is
4.5:1). On `--ab-surface-3` they are 15.5:1, 7.0:1 and 4.3:1, so `--ab-text-3` is for disabled labels only. The accent
is 21:1 against black and its ink 21:1 against the accent; `--ab-danger` is 6.6:1 on `--ab-surface-2`.

### The old names still work

`--a-browser-frame`, `--a-browser-sidebar-bg`, `--a-browser-panel-bg`, `--a-browser-text`, `--a-browser-muted`,
`--a-browser-surface`, `--a-browser-grid`, `--a-browser-accent`, `--a-browser-accent-soft`, `--a-browser-accent-ink`,
`--a-browser-empty-bg`, `--a-browser-pill-fg` and `--a-browser-ink` are now aliases of the tokens, because the sidebar,
the theme code and the wallpaper palette read and write them. Changing a token changes all of them.

To give the browser a different accent, change `--ab-accent` (and `--ab-accent-ink` to the color that reads on it) in
that one file. A space with its own color, or a wallpaper, still overrides the accent for that space, as before.

## Dark is the default, and it stays

- `browser/app/profile/firefox.js` sets `layout.css.prefers-color-scheme.content-override` = 0 and
  `browser.theme.toolbar-theme` = 0, so a fresh profile opens dark and websites are asked for dark.
- A Browser's own windows read that setting in `a-browser-window.js` (`ABrowserScheme`) and put `[a-browser-light]` on
  the window when Light is chosen.
- The new tab page and the settings page used to follow the **desktop** (`@media (prefers-color-scheme: light)`), which
  is how a dark browser ended up with a light new tab on a light Windows. They now read `[a-browser-light]` from the
  window that holds them (`syncLook()` in `a-browser-newtab.js` and `about-a-browser.js`) and follow the browser.
- The welcome tour, the new tab page, the settings page and every stock page carry `color-scheme: dark` from the token
  file, so native widgets (scrollbars, form controls, menus) are dark too.
- The stock pages (about:preferences, about:addons, the Library, dialogs) always take the dark tokens: they cannot read
  A Browser's Look setting, and a black browser with a white add-ons page was the bug being fixed.

## Files

| File | What changed |
| --- | --- |
| `source/browser/components/a-browser-settings/content/a-browser-tokens.css` | new: the tokens, the light block, and the mapping of Firefox's own chrome variables onto the tokens |
| `source/browser/components/a-browser-settings/jar.mn` | packages the token file |
| `patches/browser_themes_shared_browser-shared.css.patch` | chrome: `@import` of the tokens; every hardcoded grey, accent and panel color replaced by a token; the sidebar's own palette block removed |
| `patches/browser_themes_shared_preferences_preferences.css.patch` | `@import` of the tokens for about:preferences |
| `patches/toolkit_themes_shared_global-shared.css.patch` | `@import` of the tokens for every XUL window (the Library, dialogs, prompts) and `-moz-Dialog` replaced by `--ab-surface` |
| `patches/toolkit_themes_shared_in-content_common-shared.css.patch` | `@import` of the tokens for about:preferences and about:addons |
| `source/.../content/a-browser-newtab.css`, `a-browser-newtab.js` | new tab page on the tokens; light comes from the window, not the desktop |
| `source/.../content/about-a-browser.css`, `about-a-browser.js` | settings page on the tokens; the sixteen tile colors are gone; light comes from the window |
| `source/browser/components/a-browser-welcome/content/welcome.css` | the first-run tour on the tokens (it was magenta on warm grey) |
| `source/.../content/a-browser-agents-page.css`, `a-browser-mods-page.css` | the last stray colors (a brown dot, white knobs) on tokens |
| `source/.../content/a-browser-sidebar.js`, `a-browser-theme.js` | the default accent is the token instead of `#d4d4d8` / `#9d8cff` |

## Before and after, surface by surface

| Surface | Before | After |
| --- | --- | --- |
| Window frame, gaps, tab strip base | `#131216` | `#000000` |
| Toolbar / nav bar | `#131216` (frame) | `#050506` |
| Sidebar | `#17171b` | `#0a0a0c` |
| Menus, popups, panels | `#1c1c22` / `#24222a` / `#42414d` (stock) | `#141417` |
| Find bar | `#1c1c22` (`color-mix` with white) | `#141417` |
| Address bar field | `rgb(255 255 255 / .07)` | `--ab-surface-2` at rest, `--ab-fill` while typing |
| Selected row / open menu item | `rgba(157,140,255,.22)` and `rgba(255,255,255,.13)` mixed | `rgba(255,255,255,0.16)` |
| Sidebar text | `#ececf1` | `#f7f7f8` |
| Muted text | `rgba(236,236,241,.56)` | `#a7a7af` |
| Accent (focus, selection, primary) | `#9d8cff` (sidebar), `#ce5caa` (welcome, chrome fallback), `#7aa2f7`, `#d4d4d8` (default) | `#ffffff` |
| Text on the accent | `#fff` / `#15121f` / `#111` by rule | `#000000` |
| New tab page background | `#141417` | `#000000` |
| New tab page field | `#26252c` | `#141417` |
| Settings page background | `color-mix(accent 7%, #1c1b22)` | `#000000` |
| Settings cards | `color-mix(accent 9%, …)` | `#0a0a0c` |
| Settings icon tiles | sixteen different colors (`#8b6cf0`, `#3d8bfd`, `#f08c2e`, …) | `#1e1e23`, accent when current |
| Welcome tour background | `#0d0c0b` | `#000000` |
| Welcome tour cards | `rgba(30,28,32,.93)` / `#2a282e` | `#141417` at 93% / `#1e1e23` |
| Welcome tour accent | `#ce5caa` (magenta) | `#ffffff` |
| about:preferences canvas | `#1c1b22` | `#000000` |
| about:preferences boxes | `#23222b` | `#0a0a0c` |
| about:preferences panels | `#42414d` | `#141417` |
| about:preferences borders | `#5b5b66` | `rgba(255,255,255,0.08)` |
| about:addons | same stock tokens as preferences | `#000000` / `#0a0a0c` / `#141417` |
| Library, dialogs, prompts | `-moz-Dialog` (the desktop's grey) | `#0a0a0c` with `#f7f7f8` text |
| Private window sidebar | `#1b1424` + `#b58cff` accent | `#120f16`, accent stays the one white |
| Light mode | `#e6e5ec` frame, `#efeef4` sidebar, `#1c1a23` text, `#9d8cff` accent | `#e9e9ec` frame, `#ffffff` sidebar, `#111113` text, `#111113` accent |

## Checking it

- Every color in the touched files is either a token or a shadow/glass alpha; the token audit finds no `var(--ab-…)`
  that is not defined and no token that is not used.
- The four patches apply cleanly to the Firefox 162.0.1 files (`git apply -p1 --reject`, no rejects).
- The stylesheets parse with no errors (tinycss2), and braces balance in all ten files.
