"""Test isolation: point all persistent data at a throw-away directory.

Must run before any `services.*` module is imported, because the data path is
resolved at import time.
"""

import os
import tempfile

os.environ["SEO_STUDIO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-studio-test-")
