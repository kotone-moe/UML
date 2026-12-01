# -*- coding: utf-8 -*-
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parent
DATA = json.loads((BASE / "domain.json").read_text(encoding="utf-8"))

TOP_UCS = DATA["topUseCases"]
ACTORS = DATA["actors"]
ASSOCIATIONS = DATA["associations"]
GENERALIZATION = DATA["generalization"]
MAIN_DIAGRAM = "UseCaseDiagram 1 уровень"
MAIN_DIAGRAM_FILE = MAIN_DIAGRAM.replace(" ", "_") + ".png"

TOTAL_UCS = len(TOP_UCS) + sum(len(t["subs"]) for t in TOP_UCS)


def diagram_name(top):
    return f"UseCaseDiagram 2 уровень {top['name']}"


def diagram_file(name, full=True):
    sub = "diagrams" if full else "diagrams/print"
    return BASE / sub / (name.replace(" ", "_") + ".png")


# ---------- normalized relation registries ----------
INCLUDES = []
for r in DATA["topIncludes"]:
    INCLUDES.append({
        "from": r["from"], "to": r["to"], "doc": r["doc"],
        "level": "1-й", "diagram": MAIN_DIAGRAM,
        "owner": None,
    })
for top in TOP_UCS:
    for s in top["subs"]:
        if s["kind"] == "include":
            INCLUDES.append({
                "from": top["name"], "to": s["name"], "doc": s["relationDoc"],
                "level": "2-й", "diagram": diagram_name(top),
                "owner": top["name"],
            })

EXTENDS = []
for r in DATA["topExtends"]:
    EXTENDS.append({
        "from": r["from"], "base": r["to"], "condition": r["condition"],
        "epName": r["epName"], "note": r["note"], "doc": r["doc"],
        "level": "1-й", "diagram": MAIN_DIAGRAM, "owner": None,
    })
for top in TOP_UCS:
    for s in top["subs"]:
        if s["kind"] == "extend":
            EXTENDS.append({
                "from": s["name"], "base": s["baseName"], "condition": s["condition"],
                "epName": s["epName"], "note": s["note"], "doc": s["relationDoc"],
                "level": "2-й", "diagram": diagram_name(top), "owner": top["name"],
            })

assert len(INCLUDES) == DATA["counts"]["includes"], len(INCLUDES)
assert len(EXTENDS) == DATA["counts"]["extends"], len(EXTENDS)


# ---------- docx helpers ----------
def set_style_font(style, name="Times New Roman", size=None, bold=None, color=None):
    style.font.name = name
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)
    if size is not None:
        style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color


def set_run_font(run, size=12, bold=None, italic=None, color=None):
    run.font.name = "Times New Roman"
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), "Times New Roman")
    run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def body(text, first_indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=4):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = align
    p.paragraph_format.first_line_indent = Cm(1.25) if first_indent else Cm(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(text)
    set_run_font(r, 12)
    return p


def body_label(label, text):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Cm(1.25)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    r1 = p.add_run(label)
    set_run_font(r1, 12, bold=True)
    r2 = p.add_run(text)
    set_run_font(r2, 12)
    return p


def heading(text, level):
    p = doc.add_heading(text, level=level)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(12 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(6)
    for r in p.runs:
        set_run_font(r, {1: 18, 2: 15, 3: 13, 4: 12}[level], bold=True,
                     color=RGBColor(0, 0, 0))
    return p


def bullet(text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Cm(0.85)
    p.paragraph_format.first_line_indent = Cm(-0.45)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(text)
    set_run_font(r, 12)
    return p


TABLE_NO = 0
FIG_NO = 0


def caption(text, kind="table"):
    global TABLE_NO, FIG_NO
    if kind == "table":
        TABLE_NO += 1
        label = f"Таблица {TABLE_NO} — {text}"
    else:
        FIG_NO += 1
        label = f"Рисунок {FIG_NO} — {text}"
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6 if kind == "table" else 4)
    p.paragraph_format.space_after = Pt(2 if kind == "table" else 8)
    p.paragraph_format.keep_with_next = kind == "table"
    r = p.add_run(label)
    set_run_font(r, 11, italic=True)
    return p


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def cell_text(cell, text, bold=False, size=9.5, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run(str(text))
    set_run_font(r, size, bold=bold)


def table(headers, rows, widths, size=9.5):
    global TABLE_NO
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tbl_pr = t._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)

    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        cell_text(c, h, bold=True, size=size, align=WD_ALIGN_PARAGRAPH.CENTER)
        shade(c, "D9E2F3")
        c.width = Cm(widths[i])
    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    tr_pr.append(th)
    cs = OxmlElement("w:cantSplit")
    tr_pr.append(cs)

    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cell_text(cells[i], val, size=size)
            cells[i].width = Cm(widths[i])
        row_tr_pr = t.rows[-1]._tr.get_or_add_trPr()
        row_cs = OxmlElement("w:cantSplit")
        row_tr_pr.append(row_cs)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


def figure(path, text, width=16.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(path), width=Cm(width))
    caption(text, "figure")


def page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    set_run_font(run, 10)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "1"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(txt)
    run._r.append(fld_end)


def new_page():
    doc.add_page_break()


# ---------- document setup ----------
doc = Document()
section = doc.sections[0]
section.page_width = Cm(21)
section.page_height = Cm(29.7)
section.top_margin = Cm(2)
section.bottom_margin = Cm(2)
section.left_margin = Cm(2)
section.right_margin = Cm(2)
section.different_first_page_header_footer = True
page_number_footer(section)

for style_name in ("Normal", "List Bullet", "List Number", "Caption"):
    try:
        set_style_font(doc.styles[style_name], "Times New Roman", 12)
    except KeyError:
        pass
for level, size in ((1, 18), (2, 15), (3, 13), (4, 12)):
    st = doc.styles[f"Heading {level}"]
    set_style_font(st, "Times New Roman", size, True, RGBColor(0, 0, 0))
    st.font.italic = False
    st.paragraph_format.space_before = Pt(12)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.keep_with_next = True

doc.core_properties.title = "Продажа авиабилетов для авиакомпании — UML-модель прецедентов"
doc.core_properties.subject = "Документация вариантов использования"
doc.core_properties.author = "UML-модель"

# ---------- title page ----------
for _ in range(5):
    doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("ПРОДАЖА АВИАБИЛЕТОВ\nДЛЯ АВИАКОМПАНИИ")
set_run_font(r, 26, bold=True)
p.paragraph_format.space_after = Pt(18)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("UML-модель прецедентов")
set_run_font(r, 20, bold=True)
p.paragraph_format.space_after = Pt(8)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Документация к диаграммам вариантов использования")
set_run_font(r, 15)
p.paragraph_format.space_after = Pt(30)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run(
    f"{len(TOP_UCS)} прецедентов верхнего уровня · {DATA['counts']['subUseCases']} детализирующих прецедентов\n"
    f"{len(ACTORS)} акторов · {DATA['counts']['includes']} include · {DATA['counts']['extends']} extend · "
    f"{DATA['counts']['associations']} ассоциаций · {DATA['counts']['diagrams']} диаграмм"
)
set_run_font(r, 12)
p.paragraph_format.space_after = Pt(150)

for text in ("Файл модели: Продажа_авиабилетов_UseCase.mdj",
             "Среда моделирования: StarUML 7.1.0",
             "2026 г."):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    set_run_font(r, 12)

new_page()

# ---------- 1. general ----------
heading("1. Общие сведения о модели", 1)
body(
    "Модель прецедентов описывает функциональные требования к системе продажи авиабилетов "
    "авиакомпании. Система предназначена для поиска и бронирования рейсов, оплаты и выпуска "
    "электронных билетов, управления бронированиями, возврата и обмена билетов, кассового "
    "обслуживания клиентов, управления расписанием, тарифами и акциями, а также формирования "
    "отчётов о продажах."
)
body(
    "Диаграммы построены в нотации UML 2.x и сохранены в проекте StarUML 7.1.0. Верхний уровень "
    "модели содержит восемь прецедентов, каждый из которых детализирован отдельной диаграммой "
    "второго уровня. Все прецеденты и связи снабжены текстовой документацией в свойствах элементов "
    "модели и в настоящем документе."
)

caption("Состав модели")
table(
    ["Показатель", "Значение"],
    [
        ["Прецеденты верхнего уровня", str(len(TOP_UCS))],
        ["Детализирующие прецеденты", str(DATA["counts"]["subUseCases"])],
        ["Всего прецедентов", str(TOTAL_UCS)],
        ["Акторы", str(len(ACTORS))],
        ["Ассоциации «актор — прецедент»", str(len(ASSOCIATIONS))],
        ["Отношения include", str(len(INCLUDES))],
        ["Отношения extend", str(len(EXTENDS))],
        ["Генерализация акторов", "1"],
        ["Точки расширения", str(len(EXTENDS))],
        ["Диаграммы прецедентов", str(DATA["counts"]["diagrams"])],
    ],
    [10.5, 5.0],
    size=10.5,
)

heading("1.1. Правила моделирования", 2)
for text in (
    "Акторы обозначают внешних пользователей и внешние системы. Между акторами допускается "
    "только отношение генерализации.",
    "Прецеденты описывают законченное действие, результат которого ценен для актора. Каждый "
    "прецедент детализирован до уровня, на котором его реализация понятна исполнителю.",
    "Между прецедентами используются только отношения include и extend. Ассоциации между "
    "прецедентами отсутствуют.",
    "Ассоциации связывают актора с прецедентом. Если актор инициирует выполнение прецедента, "
    "ассоциация направлена от актора к прецеденту.",
    "Для каждого отношения extend у базового прецедента объявлена точка расширения с именем "
    "расширяющего прецедента.",
    "Каждое отношение extend сопровождается примечанием вида [условие] (точка расширения), "
    "соединённым с линией отношения связью NoteLink.",
    "Общий прецедент для нескольких акторов использовался бы только при полностью идентичной "
    "реализации для всех акторов; в данной модели каждый прецедент закреплён за одним основным "
    "актором.",
):
    bullet(text)

# ---------- 2. actors ----------
new_page()
heading("2. Акторы", 1)
body(
    "Акторы модели разделены на пассажиров, сотрудников авиакомпании и внешнюю платёжную "
    "систему. Зарегистрированный пассажир является частным случаем пассажира и связан с ним "
    "отношением генерализации."
)

heading("2.1. Перечень акторов", 2)
caption("Акторы системы")
actor_rows = []
for i, a in enumerate(ACTORS, 1):
    actor_rows.append([i, a["name"], a["type"], a["parentName"] or "—"])
table(
    ["№", "Актор", "Тип", "Родительский актор"],
    actor_rows,
    [1.0, 4.6, 7.2, 3.2],
)

for i, a in enumerate(ACTORS, 2):
    heading(f"2.{i}. {a['name']}", 2)
    body(a["doc"])
    if a["parentName"]:
        body_label("Родительский актор: ", a["parentName"] + ".")
    else:
        body_label("Родительский актор: ", "отсутствует (базовый актор).")

heading(f"2.{len(ACTORS) + 2}. Отношение генерализации акторов", 2)
body(GENERALIZATION["doc"])
body_label(
    "Направление отношения: ",
    f"от актора «{GENERALIZATION['child']}» к актору «{GENERALIZATION['parent']}» "
    "(стрелка с треугольным наконечником направлена к родительскому актору).",
)

# ---------- 3. top level ----------
new_page()
heading("3. Диаграмма прецедентов верхнего уровня", 1)
body(
    "На верхнем уровне выделены восемь прецедентов, соответствующих основным направлениям "
    "деятельности системы. Прецеденты сгруппированы внутри границы системы; акторы расположены "
    "снаружи. Слева показаны пассажиры и сотрудники, инициирующие основные сценарии, справа — "
    "внешние участники: платёжная система, менеджер по расписанию и финансовый аналитик."
)
figure(diagram_file(MAIN_DIAGRAM), "Диаграмма прецедентов верхнего уровня")

caption("Прецеденты верхнего уровня")
top_rows = []
for i, t in enumerate(TOP_UCS, 1):
    inc = sum(1 for s in t["subs"] if s["kind"] == "include")
    ext = sum(1 for s in t["subs"] if s["kind"] == "extend")
    eps = sum(1 for e in EXTENDS if e["base"] == t["name"])
    top_rows.append([
        i, t["name"], ", ".join(t["actors"]), len(t["subs"]), inc, ext, eps,
    ])
table(
    ["№", "Прецедент", "Акторы", "Детал.", "Include", "Extend", "Точки расш."],
    top_rows,
    [0.9, 4.8, 4.6, 1.5, 1.6, 1.5, 2.0],
)

heading("3.1. Отношения верхнего уровня", 2)
body(
    "На верхней диаграмме использованы оба требуемых типа зависимости: include и extend. "
    "Включение показывает обязательную часть базового сценария, расширение — необязательное "
    "поведение при выполнении условия."
)
caption("Отношения зависимости верхнего уровня")
rel_rows = []
for r in DATA["topIncludes"]:
    rel_rows.append([1, "include", r["from"], r["to"], "—"])
for r in DATA["topExtends"]:
    rel_rows.append([2, "extend", r["from"], r["to"], r["condition"]])
table(
    ["№", "Тип", "Исходный / расширяющий прецедент", "Целевой / базовый прецедент", "Условие"],
    rel_rows,
    [0.9, 2.0, 5.6, 5.0, 3.0],
)

for r in DATA["topIncludes"]:
    body_label(f"Отношение include «{r['from']}» → «{r['to']}». ", r["doc"])
for r in DATA["topExtends"]:
    body_label(f"Отношение extend «{r['from']}» → «{r['to']}». ", r["doc"])
body_label("Примечание на диаграмме: ", DATA["topExtends"][0]["note"] + ".")

# ---------- 4. level 2 ----------
new_page()
heading("4. Детализация прецедентов верхнего уровня", 1)
body(
    "Для каждого прецедента верхнего уровня построена отдельная диаграмма второго уровня. "
    "Детализирующие прецеденты связаны с базовым отношением include, если их выполнение "
    "обязательно, или extend, если они выполняются только при указанном условии. Для каждого "
    "отношения extend у базового прецедента создана точка расширения, а на диаграмме размещено "
    "примечание с условием и именем точки расширения."
)

for ti, top in enumerate(TOP_UCS, 1):
    heading(f"4.{ti}. {top['name']}", 2)
    body(top["doc"])
    body_label("Акторы: ", ", ".join(top["actors"]) + ".")
    figure(
        diagram_file(diagram_name(top)),
        f"Детализация прецедента «{top['name']}»",
    )

    top_eps = [e for e in EXTENDS if e["base"] == top["name"]]
    if top_eps:
        body_label("Точки расширения: ", f"для прецедента объявлено {len(top_eps)} точки расширения.")
        caption(f"Точки расширения прецедента «{top['name']}»")
        table(
            ["Точка расширения", "Условие", "Расширяющий прецедент", "Диаграмма"],
            [[e["epName"], e["condition"], e["from"], e["diagram"]] for e in top_eps],
            [4.2, 4.8, 4.6, 3.0],
        )
    else:
        body("Прецедент не является базовым для отношений extend; точки расширения отсутствуют.")

    caption(f"Детализирующие прецеденты «{top['name']}»")
    sub_rows = []
    for si, s in enumerate(top["subs"], 1):
        sub_rows.append([
            si, s["name"], s["kind"], s["baseName"],
            s["condition"] if s["kind"] == "extend" else "—",
            s["epName"] if s["kind"] == "extend" else "—",
        ])
    table(
        ["№", "Прецедент", "Связь", "Базовый прецедент", "Условие", "Точка расш."],
        sub_rows,
        [0.8, 4.7, 1.5, 3.7, 3.5, 2.8],
    )

    heading("Документация детализирующих прецедентов", 3)
    for si, s in enumerate(top["subs"], 1):
        heading(f"4.{ti}.{si}. {s['name']}", 4)
        body(s["doc"])
        kind = s["kind"]
        if kind == "include":
            body_label(
                f"Отношение include с прецедентом «{s['baseName']}». ",
                s["relationDoc"],
            )
        else:
            body_label(
                f"Отношение extend с прецедентом «{s['baseName']}». ",
                s["relationDoc"],
            )
            body_label("Примечание на диаграмме: ", s["note"] + ".")

    if ti < len(TOP_UCS):
        new_page()

# ---------- 5. relations ----------
new_page()
heading("5. Документация отношений", 1)
body(
    "В разделе собраны все отношения модели: ассоциации акторов с прецедентами, включения, "
    "расширения и генерализация акторов. Для отношений extend дополнительно приведены условия, "
    "точки расширения и тексты примечаний."
)

heading("5.1. Ассоциации «актор — прецедент»", 2)
body(
    "Ассоциации показывают участие акторов в прецедентах. Направленная ассоциация означает, "
    "что актор инициирует прецедент; ненаправленная используется, когда система взаимодействует "
    "с внешним участником без выраженного инициатора."
)
caption("Ассоциации акторов с прецедентами")
assoc_rows = []
for i, a in enumerate(ASSOCIATIONS, 1):
    assoc_rows.append([
        i, a["actor"], a["uc"],
        "направленная (актор → прецедент)" if a["directed"] else "ненаправленная",
    ])
table(
    ["№", "Актор", "Прецедент", "Направленность"],
    assoc_rows,
    [0.9, 4.8, 5.4, 5.4],
)
for i, a in enumerate(ASSOCIATIONS, 1):
    body_label(f"5.1.{i}. «{a['actor']}» — «{a['uc']}». ", a["doc"])

heading("5.2. Отношения include", 2)
body(
    "Отношение include выбрано там, где функциональность включаемого прецедента используется "
    "безусловно при реализации базового прецедента."
)
caption("Отношения include")
inc_rows = []
for i, r in enumerate(INCLUDES, 1):
    inc_rows.append([i, r["from"], r["to"], r["level"], r["diagram"]])
table(
    ["№", "Базовый прецедент", "Включаемый прецедент", "Ур.", "Диаграмма"],
    inc_rows,
    [0.8, 4.8, 4.8, 1.0, 5.6],
    size=9,
)
for i, r in enumerate(INCLUDES, 1):
    body_label(f"5.2.{i}. «{r['from']}» → «{r['to']}». ", r["doc"])

heading("5.3. Отношения extend", 2)
body(
    "Отношение extend выбрано там, где функциональность расширяющего прецедента используется "
    "только при выполнении указанного условия. Для каждого отношения у базового прецедента "
    "объявлена точка расширения."
)
caption("Отношения extend")
ext_rows = []
for i, r in enumerate(EXTENDS, 1):
    ext_rows.append([i, r["from"], r["base"], r["condition"], r["epName"], r["level"]])
table(
    ["№", "Расширяющий прецедент", "Базовый прецедент", "Условие", "Точка расш.", "Ур."],
    ext_rows,
    [0.7, 4.0, 3.8, 3.9, 3.6, 1.0],
    size=9,
)
for i, r in enumerate(EXTENDS, 1):
    body_label(f"5.3.{i}. «{r['from']}» → «{r['base']}». ", r["doc"])
    body_label("Условие: ", f"[{r['condition']}]. Точка расширения: «{r['epName']}». "
                             f"Примечание: {r['note']}.")

heading("5.4. Генерализация акторов", 2)
body(GENERALIZATION["doc"])
body_label(
    "Направление: ",
    f"«{GENERALIZATION['child']}» → «{GENERALIZATION['parent']}».",
)

heading("5.5. Точки расширения", 2)
body(
    "Точки расширения хранятся в свойствах базовых прецедентов и отображаются в отдельной "
    "секции прецедента на диаграмме. Каждая точка соответствует одному отношению extend."
)
caption("Реестр точек расширения")
ep_rows = []
for i, r in enumerate(EXTENDS, 1):
    ep_rows.append([i, r["base"], r["epName"], r["condition"], r["from"], r["level"]])
table(
    ["№", "Базовый прецедент", "Точка расширения", "Условие", "Расширяющий прецедент", "Ур."],
    ep_rows,
    [0.7, 3.9, 3.8, 3.8, 3.8, 1.0],
    size=8.5,
)

heading("5.6. Примечания к отношениям extend", 2)
body(
    "Каждое отношение extend снабжено примечанием с условием и именем точки расширения. "
    "Примечание соединено с линией отношения связью NoteLink."
)
caption("Примечания на диаграммах")
note_rows = []
for i, r in enumerate(EXTENDS, 1):
    note_rows.append([i, r["note"], f"«{r['from']}» → «{r['base']}»", r["level"]])
table(
    ["№", "Текст примечания", "Отношение", "Уровень"],
    note_rows,
    [0.8, 9.2, 5.0, 2.0],
    size=9,
)

# ---------- 6. diagrams ----------
new_page()
heading("6. Перечень диаграмм", 1)
body(
    "Все диаграммы экспортированы в PNG. Файлы расположены в каталоге diagrams, уменьшенные "
    "копии для печати — в каталоге diagrams/print."
)
caption("Диаграммы проекта")
diag_rows = [[1, MAIN_DIAGRAM, MAIN_DIAGRAM_FILE, "8 прецедентов верхнего уровня, акторы, include и extend"]]
for i, top in enumerate(TOP_UCS, 2):
    diag_rows.append([
        i, diagram_name(top), diagram_name(top).replace(" ", "_") + ".png",
        f"Детализация прецедента «{top['name']}»",
    ])
table(
    ["№", "Диаграмма", "Файл", "Содержание"],
    diag_rows,
    [0.8, 5.2, 7.2, 3.8],
    size=8.5,
)

# ---------- 7. how to open ----------
heading("7. Открытие модели в StarUML 7.1.0", 1)
steps = [
    "Запустить StarUML 7.1.0.",
    "Выполнить File → Open и выбрать файл Продажа_авиабилетов_UseCase.mdj.",
    "В Model Explorer раскрыть модель «Use case». В ней находятся акторы, прецеденты и девять диаграмм.",
    "Открыть диаграмму двойным щелчком. Диаграмма «UseCaseDiagram 1 уровень» является диаграммой по умолчанию.",
    "Для просмотра точек расширения выделить базовый прецедент и открыть Properties → Extension Points.",
    "Для просмотра документации выделить элемент модели и открыть Properties → Documentation.",
    "Для экспорта диаграммы нажать правой кнопкой на её вкладке и выбрать Export Diagram → PNG или SVG.",
]
for i, s in enumerate(steps, 1):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.left_indent = Cm(0.75)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(f"{i}. {s}")
    set_run_font(r, 12)

doc.save(BASE / "Документация_UseCase.docx")

# =====================================================================
# Markdown version
# =====================================================================
md = []
md.append("# Продажа авиабилетов для авиакомпании")
md.append("")
md.append("## UML-модель прецедентов")
md.append("")
md.append("Документация к диаграммам вариантов использования. Файл модели: "
          "`Продажа_авиабилетов_UseCase.mdj` (StarUML 7.1.0).")
md.append("")
md.append(f"- Прецедентов верхнего уровня: **{len(TOP_UCS)}**")
md.append(f"- Детализирующих прецедентов: **{DATA['counts']['subUseCases']}**")
md.append(f"- Всего прецедентов: **{TOTAL_UCS}**")
md.append(f"- Акторов: **{len(ACTORS)}**")
md.append(f"- Отношений include: **{len(INCLUDES)}**")
md.append(f"- Отношений extend: **{len(EXTENDS)}**")
md.append(f"- Ассоциаций «актор — прецедент»: **{len(ASSOCIATIONS)}**")
md.append(f"- Диаграмм: **{DATA['counts']['diagrams']}**")
md.append("")

md.append("## 1. Общие сведения о модели")
md.append("")
md.append("Модель прецедентов описывает функциональные требования к системе продажи авиабилетов "
          "авиакомпании. Система предназначена для поиска и бронирования рейсов, оплаты и выпуска "
          "электронных билетов, управления бронированиями, возврата и обмена билетов, кассового "
          "обслуживания клиентов, управления расписанием, тарифами и акциями, а также формирования "
          "отчётов о продажах.")
md.append("")
md.append("### Правила моделирования")
md.append("")
for text in (
    "Акторы обозначают внешних пользователей и внешние системы; между акторами допускается только генерализация.",
    "Прецеденты описывают законченное действие, результат которого ценен для актора.",
    "Между прецедентами используются только include и extend; ассоциации между прецедентами отсутствуют.",
    "Ассоциации связывают актора с прецедентом; направление выбирается от инициатора.",
    "Для каждого extend у базового прецедента объявлена точка расширения.",
    "Каждое extend сопровождается примечанием вида [условие] (точка расширения), соединённым NoteLink.",
):
    md.append(f"- {text}")
md.append("")

md.append("## 2. Акторы")
md.append("")
md.append("| № | Актор | Тип | Родительский актор |")
md.append("|---|---|---|---|")
for i, a in enumerate(ACTORS, 1):
    md.append(f"| {i} | {a['name']} | {a['type']} | {a['parentName'] or '—'} |")
md.append("")
for i, a in enumerate(ACTORS, 2):
    md.append(f"### 2.{i}. {a['name']}")
    md.append("")
    md.append(a["doc"])
    md.append("")
    md.append(f"**Родительский актор:** {a['parentName'] or 'отсутствует (базовый актор)'}.")
    md.append("")
md.append(f"### 2.{len(ACTORS) + 2}. Отношение генерализации акторов")
md.append("")
md.append(GENERALIZATION["doc"])
md.append("")
md.append(f"**Направление:** «{GENERALIZATION['child']}» → «{GENERALIZATION['parent']}».")
md.append("")

md.append("## 3. Диаграмма прецедентов верхнего уровня")
md.append("")
md.append("На верхнем уровне выделены восемь прецедентов, соответствующих основным направлениям "
          "деятельности системы. Слева расположены пассажиры и сотрудники, справа — внешние "
          "участники: платёжная система, менеджер по расписанию и финансовый аналитик.")
md.append("")
md.append(f"![Диаграмма прецедентов верхнего уровня](diagrams/{MAIN_DIAGRAM_FILE})")
md.append("")
md.append("*Рисунок 1 — Диаграмма прецедентов верхнего уровня*")
md.append("")
md.append("| № | Прецедент | Акторы | Детализ. | Include | Extend | Точки расш. |")
md.append("|---|---|---|---|---|---|---|")
for i, t in enumerate(TOP_UCS, 1):
    inc = sum(1 for s in t["subs"] if s["kind"] == "include")
    ext = sum(1 for s in t["subs"] if s["kind"] == "extend")
    eps = sum(1 for e in EXTENDS if e["base"] == t["name"])
    md.append(f"| {i} | {t['name']} | {', '.join(t['actors'])} | {len(t['subs'])} | {inc} | {ext} | {eps} |")
md.append("")
md.append("### 3.1. Отношения верхнего уровня")
md.append("")
md.append("| Тип | Исходный / расширяющий | Целевой / базовый | Условие |")
md.append("|---|---|---|---|")
for r in DATA["topIncludes"]:
    md.append(f"| include | {r['from']} | {r['to']} | — |")
for r in DATA["topExtends"]:
    md.append(f"| extend | {r['from']} | {r['to']} | {r['condition']} |")
md.append("")
for r in DATA["topIncludes"]:
    md.append(f"**Include «{r['from']}» → «{r['to']}».** {r['doc']}")
    md.append("")
for r in DATA["topExtends"]:
    md.append(f"**Extend «{r['from']}» → «{r['to']}».** {r['doc']}")
    md.append("")
md.append(f"**Примечание на диаграмме:** {DATA['topExtends'][0]['note']}.")
md.append("")

md.append("## 4. Детализация прецедентов верхнего уровня")
md.append("")
md.append("Для каждого прецедента верхнего уровня построена отдельная диаграмма второго уровня. "
          "Детализирующие прецеденты связаны с базовым отношением include, если их выполнение "
          "обязательно, или extend, если они выполняются только при указанном условии.")
md.append("")

for ti, top in enumerate(TOP_UCS, 1):
    md.append(f"### 4.{ti}. {top['name']}")
    md.append("")
    md.append(top["doc"])
    md.append("")
    md.append(f"**Акторы:** {', '.join(top['actors'])}.")
    md.append("")
    md.append(f"![Детализация прецедента «{top['name']}»](diagrams/{diagram_name(top).replace(' ', '_')}.png)")
    md.append("")
    md.append(f"*Рисунок {ti + 1} — Детализация прецедента «{top['name']}»*")
    md.append("")

    top_eps = [e for e in EXTENDS if e["base"] == top["name"]]
    if top_eps:
        md.append("**Точки расширения**")
        md.append("")
        md.append("| Точка расширения | Условие | Расширяющий прецедент | Уровень |")
        md.append("|---|---|---|---|")
        for e in top_eps:
            md.append(f"| {e['epName']} | {e['condition']} | {e['from']} | {e['level']} |")
        md.append("")
    else:
        md.append("Прецедент не является базовым для отношений extend; точки расширения отсутствуют.")
        md.append("")

    md.append("**Детализирующие прецеденты**")
    md.append("")
    md.append("| № | Прецедент | Отношение | Базовый прецедент | Условие | Точка расширения |")
    md.append("|---|---|---|---|---|---|")
    for si, s in enumerate(top["subs"], 1):
        md.append(f"| {si} | {s['name']} | {s['kind']} | {s['baseName']} | "
                  f"{s['condition'] if s['kind'] == 'extend' else '—'} | "
                  f"{s['epName'] if s['kind'] == 'extend' else '—'} |")
    md.append("")
    md.append(f"#### Документация детализирующих прецедентов «{top['name']}»")
    md.append("")
    for si, s in enumerate(top["subs"], 1):
        md.append(f"##### 4.{ti}.{si}. {s['name']}")
        md.append("")
        md.append(s["doc"])
        md.append("")
        md.append(f"**Отношение {s['kind']} с прецедентом «{s['baseName']}».** {s['relationDoc']}")
        md.append("")
        if s["kind"] == "extend":
            md.append(f"**Примечание на диаграмме:** {s['note']}.")
            md.append("")

md.append("## 5. Документация отношений")
md.append("")
md.append("### 5.1. Ассоциации «актор — прецедент»")
md.append("")
md.append("| № | Актор | Прецедент | Направленность |")
md.append("|---|---|---|---|")
for i, a in enumerate(ASSOCIATIONS, 1):
    md.append(f"| {i} | {a['actor']} | {a['uc']} | "
              f"{'направленная (актор → прецедент)' if a['directed'] else 'ненаправленная'} |")
md.append("")
for i, a in enumerate(ASSOCIATIONS, 1):
    md.append(f"**5.1.{i}. «{a['actor']}» — «{a['uc']}».** {a['doc']}")
    md.append("")

md.append("### 5.2. Отношения include")
md.append("")
md.append("| № | Базовый прецедент | Включаемый прецедент | Уровень | Диаграмма |")
md.append("|---|---|---|---|---|")
for i, r in enumerate(INCLUDES, 1):
    md.append(f"| {i} | {r['from']} | {r['to']} | {r['level']} | {r['diagram']} |")
md.append("")
for i, r in enumerate(INCLUDES, 1):
    md.append(f"**5.2.{i}. «{r['from']}» → «{r['to']}».** {r['doc']}")
    md.append("")

md.append("### 5.3. Отношения extend")
md.append("")
md.append("| № | Расширяющий прецедент | Базовый прецедент | Условие | Точка расширения | Уровень |")
md.append("|---|---|---|---|---|---|")
for i, r in enumerate(EXTENDS, 1):
    md.append(f"| {i} | {r['from']} | {r['base']} | {r['condition']} | {r['epName']} | {r['level']} |")
md.append("")
for i, r in enumerate(EXTENDS, 1):
    md.append(f"**5.3.{i}. «{r['from']}» → «{r['base']}».** {r['doc']}")
    md.append("")
    md.append(f"Условие: [{r['condition']}]. Точка расширения: «{r['epName']}». "
              f"Примечание: {r['note']}.")
    md.append("")

md.append("### 5.4. Генерализация акторов")
md.append("")
md.append(GENERALIZATION["doc"])
md.append("")
md.append(f"**Направление:** «{GENERALIZATION['child']}» → «{GENERALIZATION['parent']}».")
md.append("")

md.append("### 5.5. Точки расширения")
md.append("")
md.append("| № | Базовый прецедент | Точка расширения | Условие | Расширяющий прецедент | Уровень |")
md.append("|---|---|---|---|---|---|")
for i, r in enumerate(EXTENDS, 1):
    md.append(f"| {i} | {r['base']} | {r['epName']} | {r['condition']} | {r['from']} | {r['level']} |")
md.append("")

md.append("### 5.6. Примечания к отношениям extend")
md.append("")
md.append("| № | Текст примечания | Отношение | Уровень |")
md.append("|---|---|---|---|")
for i, r in enumerate(EXTENDS, 1):
    md.append(f"| {i} | {r['note']} | «{r['from']}» → «{r['base']}» | {r['level']} |")
md.append("")

md.append("## 6. Перечень диаграмм")
md.append("")
md.append("| № | Диаграмма | Файл | Содержание |")
md.append("|---|---|---|---|")
md.append(f"| 1 | {MAIN_DIAGRAM} | `diagrams/{MAIN_DIAGRAM_FILE}` | 8 прецедентов верхнего уровня, акторы, include и extend |")
for i, top in enumerate(TOP_UCS, 2):
    fname = diagram_name(top).replace(" ", "_") + ".png"
    md.append(f"| {i} | {diagram_name(top)} | `diagrams/{fname}` | Детализация прецедента «{top['name']}» |")
md.append("")

md.append("## 7. Открытие модели в StarUML 7.1.0")
md.append("")
for i, s in enumerate(steps, 1):
    md.append(f"{i}. {s}")
md.append("")

(BASE / "Документация_UseCase.md").write_text("\n".join(md), encoding="utf-8")

print("OK")
print("docx:", BASE / "Документация_UseCase.docx")
print("md:", BASE / "Документация_UseCase.md")
print("tables:", TABLE_NO, "figures:", FIG_NO)
