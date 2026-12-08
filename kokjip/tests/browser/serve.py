"""Browser-test servers: kokjip on 8794 (destinations: file + slack fake) and the demo page on 8795 (/demo.html)."""
import base64
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import fakes  # noqa: E402
import helpers as H  # noqa: E402
from kokjip import server as kserver  # noqa: E402

data = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='kokjip-browser-')
fsrv, hub = fakes.start()


def ports(raw):        # the pages name 8794 / 8795; move them with KOKJIP_TEST_PORT / KOKJIP_FAKE_PORT
    return raw.replace(b':8794', b':%d' % H.KJ_PORT).replace(b':8795', b':%d' % H.FAKE_PORT)


with open(os.path.join(HERE, 'demo.html'), 'rb') as f:
    hub.pages['/demo.html'] = ports(f.read())
with open(os.path.join(HERE, 'r5.html'), 'rb') as f:
    hub.pages['/r5.html'] = ports(f.read())
hub.pages['/red.png'] = (base64.b64decode(fakes.png_data_url(8, 6, (230, 30, 30)).split(',', 1)[1]), 'image/png')
hub.pages['/green.png'] = (base64.b64decode(fakes.png_data_url(8, 6, (20, 180, 60)).split(',', 1)[1]), 'image/png')
# a web font for the capture test: any local font file will do; it is served from memory and never copied into the repo
for font in ('/System/Library/Fonts/Supplemental/Chalkduster.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',
             'C:/Windows/Fonts/comic.ttf'):
    if os.path.exists(font):
        with open(font, 'rb') as f:
            hub.pages['/font.ttf'] = (f.read(), 'font/ttf')
        break
hub.pages['/cdn.html'] = (b'<!doctype html><html><head><meta charset="utf-8"><title>cdn</title></head><body>'
                          b'<button id="b">x</button><script src="https://cdn.jsdelivr.net/gh/example/kokjip@0.1.0/widget/kokjip.js" '
                          b'data-key="pk_test_123456" data-lang="en" defer></script></body></html>')
cfg = H.make_config(data, ['file', 'slack'], server={'allowed_hosts': [f'127.0.0.1:{H.FAKE_PORT}']})   # 8795/kokjip/ proxies to 8794
srv, app = kserver.start(cfg, log=lambda m: None)
print(f'READY {data}', flush=True)
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    kserver.stop(srv)
    fakes.stop(fsrv)
