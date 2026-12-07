"""语文声母专项练习生成器。

对应 `src/chinese/data/tixing_images/期中声母专项_gkh_示范.jpg` 的一页 5 大题结构：
  一、看词写声母     二、写出音节的声母   三、把音节补充完整
  四、分一分，合一合  五、看词写拼音

单页 A4，`sets=N` 生成 N 套独立练习（每套一页，题目各自随机）。
布局复用 `main_math.py` 同一套 `_shave/_grow` 自适应逻辑。

运行：python main_chinese_tixing.py
"""

import os
import shutil
import tempfile

from src.core import (setup_document, save_as_pdf, add_page_header,
                      add_section_title, add_spacer, page_budget_cm,
                      allocate_rows, SECTION_TITLE_CM, SPACER_CM)
from src.chinese.exercises import EXERCISES, add_exercise_section


SECTION_LABELS = ['一', '二', '三', '四', '五', '六', '七', '八', '九', '十']


def _resolve():
    """过滤题库为空的板块，返回可渲染列表。"""
    resolved = []
    for spec in EXERCISES:
        if not spec['items_fn']():
            print(f'跳过 {spec["zh"]}：题库为空')
            continue
        resolved.append(dict(spec))
    return resolved


def _row_caps(sections, budget_cm, fixed_total_cm):
    caps = []
    for s in sections:
        avail = budget_cm - fixed_total_cm
        cap = max(1, int(avail / s['height']))
        caps.append(cap)
    return caps


def _render(sections, rows, sets=1):
    doc = setup_document()
    for s_idx in range(sets):
        add_page_header(doc, '一年级语文声母专项练习',
                        page_break_before=(s_idx > 0))
        for i, sec in enumerate(sections):
            if i:
                add_spacer(doc)
            label = SECTION_LABELS[i] if i < len(SECTION_LABELS) else str(i + 1)
            add_section_title(doc, f'{label}、{sec["zh"]}')
            n_rows = rows[i]
            count = n_rows * sec['cols']
            add_exercise_section(doc, sec, count=count, rows=n_rows)
    counts = [rows[i] * sec['cols'] for i, sec in enumerate(sections)]
    return doc, counts


def _shave(rows):
    best_i, best_rows = None, 0
    for i, r in enumerate(rows):
        if r > 1 and r > best_rows:
            best_i, best_rows = i, r
    if best_i is None:
        return False
    rows[best_i] -= 1
    return True


def _grow(rows, caps, render_and_count):
    cursor = 0
    for _ in range(500):
        progressed = False
        for _ in range(len(rows)):
            i = cursor % len(rows)
            cursor += 1
            if rows[i] >= caps[i]:
                continue
            rows[i] += 1
            if render_and_count(rows) <= 1:
                progressed = True
                break
            rows[i] -= 1
            caps[i] = rows[i]
        if not progressed:
            break


def main(sets=1):
    sets = max(1, int(sets))

    sections = _resolve()
    if not sections:
        print('没有可生成的题型。')
        return

    heights = [s['height'] for s in sections]
    fixed = [SECTION_TITLE_CM + (SPACER_CM if i else 0.0)
             for i in range(len(sections))]

    probe_doc = setup_document()
    budget = page_budget_cm(probe_doc)
    caps = _row_caps(sections, budget, sum(fixed))

    # 推荐题数 → 推荐行数
    desired = []
    for s in sections:
        cols = s['cols']
        desired.append(max(1, (s['count'] + cols - 1) // cols))
    desired = [min(d, c) for d, c in zip(desired, caps)]

    rows = allocate_rows(desired, heights, fixed, budget, max_rows=caps)

    tmp_pdf = os.path.join(tempfile.gettempdir(), 'chinese_tixing_attempt.pdf')

    def render_and_count(rs):
        doc_try, _ = _render(sections, list(rs), sets=1)
        return save_as_pdf(doc_try, tmp_pdf)

    # 超页收紧
    pages = None
    for _ in range(50):
        doc, _ = _render(sections, rows, sets=1)
        pages = save_as_pdf(doc, tmp_pdf)
        if pages <= 1:
            break
        if not _shave(rows):
            break
        print(f'[收紧] 实测 {pages} 页，继续减少行数 → {rows}')

    # 还有余 → 尝试填满
    if pages <= 1:
        _grow(rows, list(caps), render_and_count)

    doc, counts = _render(sections, rows, sets=sets)
    pages = save_as_pdf(doc, tmp_pdf)

    per_set = sum(counts)
    total = per_set * sets
    filename = f'语文综合练习_声母专项_{sets}套共{total}题.pdf'
    shutil.move(tmp_pdf, filename)

    print(f'已生成 {pages} 页 PDF（{sets} 套 × 每套 {per_set} 题）：{filename}')
    if pages > sets:
        print(f'警告：实测 {pages} 页 > 预期 {sets} 页，请减少每块推荐题数。')
    print(f'每套 {per_set} 道题，分 {len(sections)} 块：')
    width = max(len(s['zh']) for s in sections)
    for i, (s, n, r) in enumerate(zip(sections, counts, rows)):
        label = SECTION_LABELS[i] if i < len(SECTION_LABELS) else str(i + 1)
        print(f'  {label}、{s["zh"]:<{width}} {n} 题'
              f'（{r} 行 × {s["cols"]} 列）')


if __name__ == '__main__':
    sets = 4
    main(sets)
