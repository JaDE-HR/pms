# -*- coding: utf-8 -*-
"""
심팩 현황판 — 산출물 첨부를 암호화해 저장소에 둡니다.

    python simpac/seal_file.py "<원본 파일 경로>"

    → simpac/docs/<원본 파일 이름>.enc
      산출물 시트 「링크」 칸에 ./docs/<원본 파일 이름>.enc 를 넣으면
      화면의 「다운로드」가 잠금 비밀번호로 풀어서 원래 이름으로 내려줍니다 (board.js 포크 simpac.2).

왜 암호화하는가
    저장소가 Public 이고 Pages 가 파일을 그대로 서빙합니다. 첨부를 평문으로 두면
    현황판 잠금과 상관없이 주소만 알면 누구나 받습니다.

· 비밀번호 = 심팩 현황판 열람 비밀번호 (_passwords.local.md 의 simpac 기록 · 화면에 찍지 않음).
  비밀번호를 바꾸면(pack.py --change) 이 첨부도 다시 만들어야 합니다.
· 형식은 _tools/pack.py · data.enc 와 같습니다.
"""
import getpass
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, '_tools'))
sys.dont_write_bytecode = True
import pack as P                                                 # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM   # noqa: E402

if __name__ == '__main__':
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        sys.exit(__doc__)
    src = sys.argv[1]
    name = os.path.basename(src)
    out_dir = os.path.join(HERE, 'docs')
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, name + '.enc')

    pw = P.read_record().get('simpac') or getpass.getpass('심팩 열람 비밀번호: ')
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
        sys.exit('🔴 왕복 검증 실패 — 이 파일을 커밋하지 마세요.')
    print('암호화 완료  %s (%d bytes) → docs/%s.enc · 왕복 검증 통과' % (name, len(plain), name))
    print('산출물 링크 칸에:  ./docs/%s.enc' % name)
