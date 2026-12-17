"""PyInstaller entrypoint for the macOS engine."""

import json
import sys

from research_radar.app_bridge.__main__ import main

if sys.argv[1:] == ["--check-tokenizers"]:
    from research_radar.analysis.reader_input import _estimate

    sample = "Hello, 世界！"
    print(json.dumps({
        encoding: _estimate([sample], encoding, len(sample.encode()))[0]
        for encoding in ("o200k_base", "deepseek_v4")
    }))
    raise SystemExit(0)

raise SystemExit(main())
