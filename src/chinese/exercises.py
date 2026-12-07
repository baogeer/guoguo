"""语文声母专项练习 5 大题的生成器 + 渲染器 + 分块。

对应 `src/chinese/data/tixing_images/期中声母专项_gkh_示范.jpg` 的 5 题结构。
原始图片放在 `src/chinese/pending_tixing/` 待处理，处理完移动到 data/ 下对应目录。
需要图片的一/三/五 改成等价纯文字题。
"""

from __future__ import annotations

import random

from docx.shared import Pt
from docx.oxml.ns import qn

from ..core import add_question_table
from .pinyin_data import (load_two_syllables, load_triple_syllables,
                          load_bullet_entries, load_words, strip_tone)


# ── 字体工具 ───────────────────────────────────────────

PINYIN_FONT = 'Arial'
HANZI_FONT = '楷体'
FONT_PT = 12
BLANK_BRACKET = '（        ）'   # 中文全角括号 + 内嵌空格给学生写答案
LONG_UNDERLINE = ' ' * 18          # 题五用，留空白让学生写拼音


def _add_run(para, text, pinyin=False, bold=False):
    run = para.add_run(text)
    run.font.size = Pt(FONT_PT)
    run.font.bold = bold
    if pinyin:
        run.font.name = PINYIN_FONT
    else:
        run.font.name = HANZI_FONT
        run._element.rPr.rFonts.set(qn('w:eastAsia'), HANZI_FONT)
    return run


# ── 共用：从数据里挑可用的词/音节 ─────────────────────

def _words_two_syllable():
    """只取 bullet 里 2 字词，返回 [(词, 拼音1, 拼音2), ...]。"""
    out = []
    seen = set()
    for _syl, word, pinyin in load_bullet_entries():
        if len(word) != 2:
            continue
        syls = pinyin.split(' ')
        if len(syls) != 2:
            continue
        if word in seen:
            continue
        seen.add(word)
        out.append((word, syls[0], syls[1]))
    # 补充 data_loader 里的 2 字词
    for word, pinyin in load_words().items():
        if len(word) != 2 or word in seen:
            continue
        syls = pinyin.split(' ')
        if len(syls) != 2:
            continue
        seen.add(word)
        out.append((word, syls[0], syls[1]))
    return out


# ── 题型一：看词写声母（首字声母） ──────────────────────

def shengmu_word_items(scope=None):
    """payload: (词, 首字声母)。"""
    out = []
    seen = set()
    for word, py1, _py2 in _words_two_syllable():
        shengmu = _first_shengmu(py1)
        if not shengmu:
            continue
        if word in seen:
            continue
        seen.add(word)
        out.append((('sw', word), (word, shengmu)))
    return out


def render_shengmu_word(para, data):
    word, _shengmu = data
    _add_run(para, word)
    _add_run(para, BLANK_BRACKET, pinyin=True)


# 所有可能的声母（按首字母判断，优先匹配两字母的 zh/ch/sh）
_SHENGMU_LIST = ['zh', 'ch', 'sh', 'b', 'p', 'm', 'f', 'd', 't', 'n', 'l',
                 'g', 'k', 'h', 'j', 'q', 'x', 'r', 'z', 'c', 's', 'y', 'w']


def _first_shengmu(pinyin: str) -> str:
    p = strip_tone(pinyin)
    for sm in _SHENGMU_LIST:
        if p.startswith(sm):
            # 排除整体认读音节 yi/wu/yu 这种情况 —— 它们的 y/w 其实不算声母，
            # 但对一年级练习无伤大雅，保留。
            return sm
    return ''


# ── 题型二：写出音节的声母 ──────────────────────────────

def shengmu_syllable_items(scope=None):
    """payload: (带调音节, 声母)。"""
    out = []
    seen = set()
    for sm, _ym, syl in load_two_syllables():
        if syl in seen:
            continue
        seen.add(syl)
        out.append((('ss', syl), (syl, sm)))
    for sm, _med, _fin, syl in load_triple_syllables():
        if syl in seen:
            continue
        seen.add(syl)
        out.append((('ss', syl), (syl, sm)))
    return out


def render_shengmu_syllable(para, data):
    syl, _sm = data
    _add_run(para, syl, pinyin=True)
    _add_run(para, BLANK_BRACKET, pinyin=True)


# ── 题型三：把音节补充完整 ──────────────────────────────

def complete_syllable_items(scope=None):
    """从 2 字词里任选一个音节挖空。payload: (词, 保留音节, 挖空位置)。

    挖空位置 blank_idx ∈ {0, 1}：0 表示挖第一个音节，1 表示挖第二个。
    """
    out = []
    seen = set()
    rnd = random.Random(0xC1)  # 让 items 顺序固定
    for word, py1, py2 in _words_two_syllable():
        if word in seen:
            continue
        seen.add(word)
        blank_idx = rnd.randint(0, 1)
        out.append((('cs', word, blank_idx), (word, py1, py2, blank_idx)))
    return out


def render_complete_syllable(para, data):
    word, py1, py2, blank_idx = data
    _add_run(para, word)
    _add_run(para, ' → ', pinyin=True)
    if blank_idx == 0:
        _add_run(para, BLANK_BRACKET, pinyin=True)
        _add_run(para, ' ' + py2, pinyin=True)
    else:
        _add_run(para, py1 + ' ', pinyin=True)
        _add_run(para, BLANK_BRACKET, pinyin=True)


# ── 题型四：分一分，合一合 ──────────────────────────────

def split_combine_items(scope=None):
    """3 种子题型打散到一个池里，key 带子题型区分。

    payload: (subtype, syllable, pieces)
      subtype='split'  → 给声母+韵母，求音节：声母 — 韵母 → （?）
      subtype='middle' → 给声母+音节，求韵母：声母 — （?）→ 音节
      subtype='triple' → 三拼音节三位都填：（?）-(?)-(?) → 音节
    """
    out = []
    seen = set()
    for sm, ym, syl in load_two_syllables():
        key = ('split', syl)
        if key not in seen:
            seen.add(key)
            out.append((key, ('split', syl, (sm, ym))))
        key = ('middle', syl)
        if key not in seen:
            seen.add(key)
            out.append((key, ('middle', syl, (sm, ym))))
    for sm, med, fin, syl in load_triple_syllables():
        key = ('triple', syl)
        if key not in seen:
            seen.add(key)
            out.append((key, ('triple', syl, (sm, med, fin))))
    return out


def render_split_combine(para, data):
    subtype, syl, pieces = data
    if subtype == 'split':
        sm, ym = pieces
        _add_run(para, f'{sm} — {ym} → ', pinyin=True)
        _add_run(para, BLANK_BRACKET, pinyin=True)
    elif subtype == 'middle':
        sm, _ym = pieces
        _add_run(para, f'{sm} — ', pinyin=True)
        _add_run(para, BLANK_BRACKET, pinyin=True)
        _add_run(para, f' → {syl}', pinyin=True)
    elif subtype == 'triple':
        bracket = '（  ）'
        _add_run(para, f'{bracket}-{bracket}-{bracket} → {syl}', pinyin=True)


# ── 题型五：看词写拼音 ──────────────────────────────────

def word_pinyin_items(scope=None):
    """payload: (词, 拼音)。pool 用 bullet_entries + load_words 合并，去重。"""
    out = []
    seen = set()
    for _syl, word, pinyin in load_bullet_entries():
        if word in seen:
            continue
        seen.add(word)
        out.append((('wp', word), (word, pinyin)))
    for word, pinyin in load_words().items():
        if word in seen:
            continue
        seen.add(word)
        out.append((('wp', word), (word, pinyin)))
    return out


def render_word_pinyin(para, data):
    word, _pinyin = data
    _add_run(para, word)
    _add_run(para, ' →' + LONG_UNDERLINE, pinyin=True)


# ── 板块元数据 ──────────────────────────────────────────

EXERCISES = [
    {
        'name': 'shengmu-word',
        'zh': '看词写声母（写出首字声母）',
        'cols': 3,
        'height': 1.0,
        'count': 6,
        'items_fn': shengmu_word_items,
        'render': render_shengmu_word,
    },
    {
        'name': 'shengmu-syllable',
        'zh': '写出下列音节的声母',
        'cols': 5,
        'height': 1.0,
        'count': 15,
        'items_fn': shengmu_syllable_items,
        'render': render_shengmu_syllable,
    },
    {
        'name': 'complete-syllable',
        'zh': '把下列音节补充完整',
        'cols': 3,
        'height': 1.1,
        'count': 6,
        'items_fn': complete_syllable_items,
        'render': render_complete_syllable,
    },
    {
        'name': 'split-combine',
        'zh': '分一分，合一合',
        'cols': 3,
        'height': 1.0,
        'count': 12,
        'items_fn': split_combine_items,
        'render': render_split_combine,
    },
    {
        'name': 'word-pinyin',
        'zh': '看词写拼音',
        'cols': 2,
        'height': 1.2,
        'count': 6,
        'items_fn': word_pinyin_items,
        'render': render_word_pinyin,
    },
]


def add_exercise_section(doc, spec, count, rows):
    """用 core.add_question_table 渲染一块题。"""
    items = spec['items_fn']()
    cols = spec['cols']
    if rows is None:
        rows = max(1, (count + cols - 1) // cols)
    return add_question_table(doc, rows=rows, cols=cols,
                              row_height_cm=spec['height'],
                              items=items, pool_key=spec['name'],
                              render=spec['render'], count=count)
