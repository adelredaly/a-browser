/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// This file contains branding-specific prefs.
// Everything here is A Browser's own: no Mozilla URL is left in this file.

pref("startup.homepage_override_url", "");
// First run opens our own welcome tour (source/browser/components/a-browser-welcome).
pref("startup.homepage_welcome_url", "chrome://browser/content/a-browser-welcome/index.html");
pref("startup.homepage_welcome_url.additional", "");

// Updates are disabled in this build (--disable-updater): the app.update.* prefs
// below are inert until the updater and the MAR certificates come back.
// The time interval between checks for a new version (in seconds).
pref("app.update.interval", 86400);
// Give the user x seconds to react before showing the big UI. default=24 hours
pref("app.update.promptWaitTime", 86400);

// URL the user can browse to by hand if every update attempt fails.
pref("app.update.url.manual", "https://github.com/adelredaly/a-browser/releases/latest");
// "More information about this update" link in the update wizard.
pref("app.update.url.details", "https://github.com/adelredaly/a-browser/releases");

// The number of days a binary is permitted to be old
// without checking for an update.  This assumes that
// app.update.checkInstallTime is true.
pref("app.update.checkInstallTime.days", 2);

// Give the user x seconds to reboot before showing a badge on the hamburger
// button. default=immediately
pref("app.update.badgeWaitTime", 0);

// Number of usages of the web console.
// If this is less than 5, then pasting code into the web console is disabled
pref("devtools.selfxss.count", 5);
