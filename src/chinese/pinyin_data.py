"""从 data/pinyin_notes 解析出可用于题型生成的音节与词数据。

区别于 data_loader.py（只抽取 `汉字（拼音）` 词对），本模块额外解析：
- `### g + a → ga`                 → 两拼音节三元组 (声母, 韵母, 带调音节)
- `### g + u + a → gua`            → 三拼音节四元组 (声母, 介音, 韵母, 带调音节)
- `- gā — 咖喱（gā lí）`           → 音节 + 示例词 + 词拼音

所有已核验 / 待核验的 pinyin_notes 都会被读取（只读，不修改）。
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .data_loader import load_word_pinyin


DATA_DIR = Path(__file__).parent / 'data' / 'pinyin_notes'

# 带调韵母表：把带调字符去调还原成不带调的韵母
_TONE_MAP = str.maketrans({
    'ā': 'a', 'á': 'a', 'ǎ': 'a', 'à': 'a',
    'ē': 'e', 'é': 'e', 'ě': 'e', 'è': 'e',
    'ī': 'i', 'í': 'i', 'ǐ': 'i', 'ì': 'i',
    'ō': 'o', 'ó': 'o', 'ǒ': 'o', 'ò': 'o',
    'ū': 'u', 'ú': 'u', 'ǔ': 'u', 'ù': 'u',
    'ǖ': 'ü', 'ǘ': 'ü', 'ǚ': 'ü', 'ǜ': 'ü',
})


def strip_tone(pinyin: str) -> str:
    """去调：bā → ba、guǒ → guo。保留 ü。"""
    return pinyin.translate(_TONE_MAP)


# 两拼：### g + a → ga
_H2_RE = re.compile(r'^###\s+([a-z]+)\s*\+\s*([a-zü]+)\s*→\s*([a-zü]+)\s*$')

# 三拼：### g + u + a → gua
_H3_RE = re.compile(
    r'^###\s+([a-z]+)\s*\+\s*([a-zü])\s*\+\s*([a-zü]+)\s*→\s*([a-zü]+)\s*$'
)

# bullet：- gā — 咖喱（gā lí）
_BULLET_RE = re.compile(
    r'^- ([a-zA-Zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü]+)'
    r'\s*[—–-]\s*'
    r'([一-鿿]+)'
    r'（([a-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü·\s]+)）'
)


@lru_cache(maxsize=1)
def _read_all():
    """返回 [(path, text), ...]，缓存一次。"""
    out = []
    if not DATA_DIR.exists():
        return out
    for p in sorted(DATA_DIR.glob('*.md')):
        try:
            out.append((p, p.read_text(encoding='utf-8')))
        except OSError:
            continue
    return out


@lru_cache(maxsize=1)
def load_two_syllables():
    """两拼音节：返回 [(声母, 韵母, 带调音节), ...]，按声母+音节唯一。

    带调音节来自 bullet（如 gā、gǎ、gà 都单独出现）。
    """
    seen = set()
    out = []
    for _p, text in _read_all():
        current_heading = None  # (声母, 韵母)
        current_is_triple = False
        for line in text.splitlines():
            m3 = _H3_RE.match(line)
            if m3:
                current_heading = (m3.group(1), m3.group(3))
                current_is_triple = True
                continue
            m2 = _H2_RE.match(line)
            if m2:
                current_heading = (m2.group(1), m2.group(2))
                current_is_triple = False
                continue
            if current_heading is None or current_is_triple:
                continue
            mb = _BULLET_RE.match(line)
            if not mb:
                continue
            syllable = mb.group(1)
            shengmu, yunmu_plain = current_heading
            # bullet 里带调的韵母部分（去掉声母）
            if syllable.startswith(shengmu):
                yunmu_toned = syllable[len(shengmu):]
            else:
                continue
            if strip_tone(yunmu_toned) != yunmu_plain:
                continue
            key = (shengmu, syllable)
            if key in seen:
                continue
            seen.add(key)
            out.append((shengmu, yunmu_toned, syllable))
    return out


@lru_cache(maxsize=1)
def load_triple_syllables():
    """三拼音节：返回 [(声母, 介音, 带调韵母, 带调音节), ...]。"""
    seen = set()
    out = []
    for _p, text in _read_all():
        current_heading = None  # (声母, 介音, 韵母)
        current_is_triple = False
        for line in text.splitlines():
            m3 = _H3_RE.match(line)
            if m3:
                current_heading = (m3.group(1), m3.group(2), m3.group(3))
                current_is_triple = True
                continue
            m2 = _H2_RE.match(line)
            if m2:
                current_heading = None
                current_is_triple = False
                continue
            if not current_is_triple or current_heading is None:
                continue
            mb = _BULLET_RE.match(line)
            if not mb:
                continue
            syllable = mb.group(1)
            shengmu, medial, final_plain = current_heading
            if not syllable.startswith(shengmu + medial):
                continue
            final_toned = syllable[len(shengmu) + len(medial):]
            if strip_tone(final_toned) != final_plain:
                continue
            key = (shengmu, syllable)
            if key in seen:
                continue
            seen.add(key)
            out.append((shengmu, medial, final_toned, syllable))
    return out


@lru_cache(maxsize=1)
def load_bullet_entries():
    """返回 [(带调音节, 词, 词拼音), ...]。词拼音按空格分音节。

    bullet 本身给出的词可能首字声母不在当前标题范围内（综合练读卷），
    保留原样返回，由上层决定是否过滤。
    """
    seen = set()
    out = []
    for _p, text in _read_all():
        for line in text.splitlines():
            mb = _BULLET_RE.match(line)
            if not mb:
                continue
            syllable = mb.group(1)
            word = mb.group(2)
            word_py = re.sub(r'\s+', ' ', mb.group(3).strip())
            syls = word_py.split(' ')
            if len(syls) != len(word):
                continue
            key = (word, word_py)
            if key in seen:
                continue
            seen.add(key)
            out.append((syllable, word, word_py))
    return out


def load_words() -> dict:
    """委托给 data_loader，返回 {词: 拼音}。"""
    return load_word_pinyin()


if __name__ == '__main__':
    print(f'两拼音节：{len(load_two_syllables())} 个')
    for row in load_two_syllables()[:8]:
        print(f'  {row}')
    print(f'三拼音节：{len(load_triple_syllables())} 个')
    for row in load_triple_syllables()[:8]:
        print(f'  {row}')
    print(f'bullet 条目：{len(load_bullet_entries())} 个')
    for row in load_bullet_entries()[:8]:
        print(f'  {row}')
    print(f'词表：{len(load_words())} 个')
