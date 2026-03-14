import os
from datetime import datetime
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.shared import Cm
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

import sys
# 导入培训课程计算模块（确保 training_course.py 在同一目录）
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)
import training_course


def set_table_border(table):
    """为表格添加黑色边框（外框和内框均为单线）"""
    tbl = table._tbl
    tblPr = tbl.tblPr
    # 创建边框元素
    borders = OxmlElement('w:tblBorders')
    for border_name in ['top', 'left', 'bottom', 'right', 'insideH', 'insideV']:
        border = OxmlElement(f'w:{border_name}')
        border.set(qn('w:val'), 'single')      # 单线
        border.set(qn('w:sz'), '8')            # 线宽 1 磅（8 * 1/8 磅）
        border.set(qn('w:space'), '0')
        border.set(qn('w:color'), '000000')    # 黑色
        borders.append(border)
    tblPr.append(borders)

def set_cell_center(cell):
    """设置单元格内容水平和垂直居中"""
    cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

def set_cell_left(cell):
    """设置单元格内容水平左对齐（垂直保持默认，不改变）"""
    cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT

def add_second_part(doc, selected_courses):
    """
    向文档添加第二部分（培训日程表格）
    参数：
        doc: Document对象
        selected_courses: 三个课程ID的列表，如 ['course01', 'course02', 'course03']
    """
    # 获取课程详细信息
    courses_info = [training_course.courses_data[cid] for cid in selected_courses]

    # 创建7行6列表格
    table = doc.add_table(rows=7, cols=6)

    # 1. 设置表格边框
    set_table_border(table)

    # 2. 设置列宽（单位：厘米）
    col_widths = [Cm(1.50), Cm(1.50), Cm(2.28), Cm(7.50), Cm(2.02), Cm(1.22)]
    for i, width in enumerate(col_widths):
        for cell in table.columns[i].cells:
            cell.width = width

    # 3. 填充表头（第0行）
    header = table.rows[0].cells
    header[0].text = '天数'
    header[1].text = '时间'
    header[2].text = '课程主题'
    header[3].text = '核心内容'
    header[4].text = '授课形式'
    header[5].text = '课时'

    # 表头行所有单元格居中
    for cell in header:
        set_cell_center(cell)

    # 4. 准备数据
    times = [
        '9:00-11:00',
        '11:00-12:00',
        '14:00-16:00',
        '16:00-17:00',
        '9:00-11:00',
        '11:00-12:00'
    ]
    forms = [
        '破冰导入、理论精讲、场景化案例研讨',
        '实操演练、总结与行动计划',
        '破冰导入、理论精讲、场景化案例研讨',
        '实操演练、总结与行动计划',
        '破冰导入、理论精讲、场景化案例研讨',
        '实操演练、总结与行动计划'
    ]
    hours = ['2', '1', '2', '1', '2', '1']
    core_contents = [
        courses_info[0]['content_a'],
        courses_info[0]['content_b'],
        courses_info[1]['content_a'],
        courses_info[1]['content_b'],
        courses_info[2]['content_a'],
        courses_info[2]['content_b']
    ]
    course_names = [info['course_name'] for info in courses_info]

    # 5. 填充数据行（索引1~6）
    for i in range(1, 7):
        row_cells = table.rows[i].cells
        # 第2列：时间
        row_cells[1].text = times[i-1]
        # 第3列：课程主题（先留空，稍后合并）
        # 第4列：核心内容
        row_cells[3].text = core_contents[i-1]
        # 第5列：授课形式
        row_cells[4].text = forms[i-1]
        # 第6列：课时
        row_cells[5].text = hours[i-1]

        # 设置对齐方式
        set_cell_center(row_cells[1])  # 时间列居中
        set_cell_center(row_cells[5])  # 课时列居中
        set_cell_left(row_cells[3])    # 核心内容列左对齐
        set_cell_left(row_cells[4])    # 授课形式列左对齐

    # 6. 合并天数列（第1列）
    # 第2~5行（索引1~4）合并为“第一天”
    first_day_cell = table.cell(1, 0).merge(table.cell(4, 0))
    first_day_cell.text = '第一天'
    set_cell_center(first_day_cell)

    # 第6~7行（索引5~6）合并为“第二天”
    second_day_cell = table.cell(5, 0).merge(table.cell(6, 0))
    second_day_cell.text = '第二天'
    set_cell_center(second_day_cell)

    # 7. 合并课程主题列（第3列）
    # 第一个课程：行1-2
    course1_cell = table.cell(1, 2).merge(table.cell(2, 2))
    course1_cell.text = course_names[0]
    set_cell_center(course1_cell)

    # 第二个课程：行3-4
    course2_cell = table.cell(3, 2).merge(table.cell(4, 2))
    course2_cell.text = course_names[1]
    set_cell_center(course2_cell)

    # 第三个课程：行5-6
    course3_cell = table.cell(5, 2).merge(table.cell(6, 2))
    course3_cell.text = course_names[2]
    set_cell_center(course3_cell)

def generate_complete_doc(input_path, user_ids: str, output_path=None):
    """
    读取本地第一部分Word文档，追加第二部分后保存为完整文档
    参数：
        input_path: 第一部分文档的路径（例如 "第一部分.docx"）
        user_ids: 用户id字符串
        output_path: 输出完整文档的路径。若为None，则自动生成带时间戳的文件名。
    """
    # 获取选中的课程列表
    selected = training_course.main(user_ids)  # 运行主函数得到三个课程ID

    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base, ext = os.path.splitext(input_path)
        # 将结果输出到 static 目录下，与 pdf_generator (ROOT_DIR/static) 一致
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        root_dir = os.path.dirname(base_dir) # 回到项目根目录
        output_dir = os.path.join(root_dir, "static")
        os.makedirs(output_dir, exist_ok=True)
        output_filename = f"团队培训方案_{timestamp}.docx"
        output_path = os.path.join(output_dir, output_filename)

    doc = Document(input_path)
    add_second_part(doc, selected)
    doc.save(output_path)
    print(f"完整文档已生成：{output_path}")
    return output_path

if __name__ == "__main__":
    # 获取当前文件绝对路径所在的目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    input_path = os.path.join(current_dir, "第一部分.docx")  # 拼接绝对路径
    user_ids="2c6f0841e492, 26618c8dc128, 88f76b9aa172"  # 示例输入
    generate_complete_doc(input_path=input_path, user_ids=user_ids)