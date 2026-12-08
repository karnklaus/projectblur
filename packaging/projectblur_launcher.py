"""PyInstaller entry point for the ProjectBlur desktop app.

This thin launcher exists so PyInstaller has a concrete script to analyze. It
adds nothing to the runtime behaviour: it simply calls the same
``projectblur.desktop.main`` the ``projectblur`` console script uses, so the
packaged executable and the developer entry point stay identical.
"""

from __future__ import annotations

import multiprocessing

from projectblur.desktop import main

if __name__ == "__main__":
    # Required so a frozen build does not re-launch the whole app in any
    # worker process spawned by a dependency.
    multiprocessing.freeze_support()
    main()
