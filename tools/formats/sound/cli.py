"""Command line of the sound codec: see soundcli.py, or `python tools/formats/sound/cli.py --help`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import soundcli                 # noqa: E402

if __name__ == "__main__":
    soundcli.main()
