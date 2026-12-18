# -*- coding: utf-8 -*-
"""
현황판 산출물 첨부를 암호화해 저장소에 둡니다 (모든 프로젝트 공용).
    python _tools/seal_file.py <프로젝트키> "<원본 파일 경로>"
    → <프로젝트키>/docs/<원본 파일 이름>.enc
      산출물 시트 「링크」 칸에 ./docs/<원본 파일 이름>.enc 를 넣으면
      화면의 「다운로드」가 잠금 비밀번호로 풀어서 원래 이름으로 내려줍니다 (board.js 1.13.0 부터).

왜 암호화하는가
    저장소가 Public 이고 Pages 가 파일을 그대로 서빙합니다. 첨부를 평문으로 두면
    현황판 잠금과 상관없이 주소만 알면 누구나 받습니다.
    🔴 고객사 폴더에 xlsx / pdf / docx / pptx 평문을 커밋하지 않습니다 (.gitignore 와 pre-commit 검사가 막습니다).

· 비밀번호 = 그 프로젝트 현황판 열람 비밀번호 (_passwords.local.md · 화면에 찍지 않음).
  비밀번호를 바꾸면(pack.py --change) 첨부도 다시 만들어야 합니다.
· 형식은 _tools/pack.py · data.enc 와 같습니다.
"""
import getpass
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import pack as P                                                 # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM   # noqa: E402

if __name__ == '__main__':
    if len(sys.argv) < 3 or not os.path.isfile(sys.argv[2]):
        sys.exit(__doc__)
    key, src = sys.argv[1], sys.argv[2]
    if not os.path.isdir(os.path.join(ROOT, key)):
        sys.exit('프로젝트 폴더가 없습니다: ' + key)
    name = os.path.basename(src)
    out_dir = os.path.join(ROOT, key, 'docs')
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, name + '.enc')

    pw = P.read_record().get(key) or getpass.getpass(key + ' 열람 비밀번호: ')
    if not pw:
        sys.exit('비밀번호가 없습니다.')
    plain = open(src, 'rb').read()
    salt, iv = os.urandom(16), os.urandom(12)
    blob = AESGCM(P.derive(pw, salt, P.ITERATIONS)).encrypt(iv, plain, None)
    with open(dst, 'wb') as f:
        f.write(P.MAGIC + struct.pack('>I', P.ITERATIONS) + salt + iv + blob)

    raw = open(dst, 'rb').read()                                 # 왕복 검증
    it = struct.unpack('>I', raw[5:9])[0]
    if AESGCM(P.derive(pw, raw[9:25], it)).decrypt(raw[25:37], raw[37:], None) != plain:
        os.remove(dst)
        sys.exit('🔴 왕복 검증 실패 — 파일을 지웠습니다.')
    print('암호화 완료  %s (%d bytes) → %s/docs/%s.enc · 왕복 검증 통과' % (name, len(plain), key, name))
