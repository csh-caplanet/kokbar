"""python3 -m kokbar_server <명령> … — bin/kokbar 가 부른다."""
import sys

from .cli import main

sys.exit(main())
