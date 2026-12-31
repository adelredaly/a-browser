# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

# Branding for A Browser. Read by the build as part of the project's confvars.
# MOZ_APP_VENDOR is NOT set here and NOT in mozconfig: mozbuild declares it as a
# project_flag with possible_origins=('implied','environment'), so it is exported
# from the environment by .github/workflows/build-windows.yml instead.
MOZ_APP_DISPLAYNAME="A Browser"
MOZ_APP_REMOTINGNAME=abrowser
MOZ_MACBUNDLE_ID=com.adelredaly.abrowser
