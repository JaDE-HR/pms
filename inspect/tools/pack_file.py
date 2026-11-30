# -*- coding: utf-8 -*-
"""검수 시나리오 첨부 파일 암호화 (영상과 같은 키, videos.json 의 files 에 등록)
사용: python inspect/tools/pack_file.py <키> <파일ID> <파일> --name "<받을 때 파일명>"
시나리오 항목에는 "files": [{"id": "<파일ID>", "label": "<버튼 글자>"}] 를 넣는다."""
import os, sys, json, base64, argparse, mimetypes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ap = argparse.ArgumentParser(); ap.add_argument('key'); ap.add_argument('id'); ap.add_argument('path'); ap.add_argument('--name')
a = ap.parse_args()
d = os.path.join(ROOT, a.key, 'inspect'); vd = os.path.join(d, 'videos')
vkey = open(os.path.join(d, 'video.local.key'), 'rb').read()
mf = os.path.join(vd, 'videos.json'); man = json.load(open(mf, encoding='utf-8'))
assert man.get('keys'), '영상 키 잠금이 없습니다. pack_video.py 를 먼저 돌리세요.'
data = open(a.path, 'rb').read(); iv = os.urandom(12)
open(os.path.join(vd, a.id + '.bin'), 'wb').write(AESGCM(vkey).encrypt(iv, data, a.id.encode()))
name = a.name or os.path.basename(a.path)
man.setdefault('files', {})[a.id] = {'file': a.id + '.bin', 'iv': base64.b64encode(iv).decode(), 'size': len(data), 'name': name,
                                    'type': mimetypes.guess_type(name)[0] or 'application/octet-stream'}
json.dump(man, open(mf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('%s: %s (%d바이트) 암호화 / files %d개' % (a.id, name, len(data), len(man['files'])))
