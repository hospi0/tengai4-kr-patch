# -*- coding: utf-8 -*-
r"""아이템·장비·기술 설명 끝맺음 명사형(하스피 11-30 «끝맺음 명사형») — 공용 라이브러리 한 줄 설명만.
2장 AREA_07#23(정글 맵) 0x06100000 넘침 해소용. review_fix 가 부름.
  «내린다·줄인다»는 능력치 이름 뒤에서만 «저하»(«축복을 내린다» 오변환 방지)."""
import re
END = r'(?=$| |…|\{0A\}|[.!]$)'
J = r'(?:을|를|이|가|은|는)'
STAT = r'공격력|방어력|민첩성?|명중률|회피율|능력|HP|TP|마력|힘|속도|레벨|확률|방어|공격'
RULES = [
    (r'(\S+?)' + J + r' (?:대폭 )?(올린다|올려 준다|상승시킨다|높인다|오른다|올라간다|상승한다|높아진다)' + END, r'\1 상승'),
    (r'(\S*(?:' + STAT + r'))' + J + r' (내린다|줄인다|줄어든다)' + END, r'\1 저하'),
    (r'(\S+?)' + J + r' (떨어뜨린다|낮춘다|저하시킨다|떨어진다|내려간다|낮아진다|저하된다)' + END, r'\1 저하'),
    (r'(\S+?)' + J + r' (회복한다|회복시킨다|회복된다|회복해 준다)' + END, r'\1 회복'),
    (r'(\S+?) (회복한다|회복된다|회복시킨다)' + END, r'\1 회복'),
    (r'(대미지|데미지)를 (준다|입힌다|가한다)' + END, r'\1'),
    (r'(\S+?)' + J + r' ([가-힣]{2})(한다|시킨다|된다)' + END, r'\1 \2'),
    (r'(\S+?) ([가-힣]{2})(한다|시킨다|된다)' + END, r'\1 \2'),
]
NOUN2_BAD = {'하지', '되지', '같이', '가득', '상쾌', '고양'}


POLISH = [(r'(\S+?)의 (HP|TP)가 (\S+) 회복', r'\1 \2 \3 회복'),      # «아군 1명의 HP가 6 회복» → «아군 1명 HP 6 회복»(하스피 «어색한 건 손봐»)
          (r'([가-힣]) 보스 무효$', r'\1, 보스 무효')]


def noun_end(t):
    o = t
    for pat, rep in RULES:
        def r(m):
            g = m.groups()
            if len(g) >= 2 and g[1] in NOUN2_BAD: return m.group(0)
            return m.expand(rep)
        t = re.sub(pat, r, t)
    if t != o:
        for pat, rep in POLISH: t = re.sub(pat, rep, t)
    return t


def is_desc(src, kind):
    return kind == '포인터' and '\\n' not in src and '{0A}' not in src and '%' not in src and len(src) >= 8 and not re.search(r'[？。！]$', src)
