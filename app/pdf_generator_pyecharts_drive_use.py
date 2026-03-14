import io
import os
import uuid
import base64
import datetime
import urllib.request
import re
from typing import List, Optional, Dict, Any

import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

from pydantic import BaseModel, Field

# PyECharts imports
from pyecharts import options as opts
from pyecharts.charts import Radar, Graph
from pyecharts.globals import ThemeType

# Playwright imports
from playwright.sync_api import sync_playwright

OUTPUT_DIR_NAME = "static"
DEFAULT_CJK_FONT = "STSong-Light"

# CHROMIUM_EXECUTABLE_PATH="/home/devbox/project/chromium-linux/chrome-linux/chrome"

report_date = datetime.datetime.now().strftime("%Y-%m-%d")   


class ScoreItem(BaseModel):
    label: str = Field(..., description="分数项名称")
    score: float = Field(..., description="分数数值")


def ensure_output_dir(base_dir: str) -> str:
    """确保输出目录存在"""
    output_dir = os.path.join(base_dir, OUTPUT_DIR_NAME)
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def _get_node_category(node_name: str, categories: list) -> int:
    """根据节点名称获取分类索引"""
    # 检查是否是因子节点
    if "高分因子" in node_name:
        return 0
    elif "一般因子" in node_name:
        return 1
    elif "低分因子" in node_name:
        return 2
    else:
        # 维度节点根据编号分配分类
        for i in range(1, 15):
            if f"维度{i}" in node_name:
                return (i - 1) % 3  # 循环分配到0,1,2分类
        return 0  # 默认分类


def _get_node_style(node_name: str) -> dict:
    """根据节点名称获取样式配置"""
    # 因子节点样式
    if "高分因子" in node_name:
        return {
            "symbolSize": 60,
            "itemStyle": {
                "color": "#ff6b6b",
                "borderColor": "#ff4757",
                "borderWidth": 3
            },
            "label": {
                "fontSize": 14,
                "fontWeight": "bold",
                "color": "#2c3e50"
            }
        }
    elif "一般因子" in node_name:
        return {
            "symbolSize": 50,
            "itemStyle": {
                "color": "#4ecdc4",
                "borderColor": "#26d0ce",
                "borderWidth": 3
            },
            "label": {
                "fontSize": 13,
                "fontWeight": "bold",
                "color": "#2c3e50"
            }
        }
    elif "低分因子" in node_name:
        return {
            "symbolSize": 50,
            "itemStyle": {
                "color": "#45b7d1",
                "borderColor": "#2e86de",
                "borderWidth": 3
            },
            "label": {
                "fontSize": 13,
                "fontWeight": "bold",
                "color": "#2c3e50"
            }
        }
    else:
        # 维度节点样式
        dimension_colors = [
            "#ff9ff3", "#54a0ff", "#5f27cd", "#00d2d3", "#ff9f43",
            "#10ac84", "#ee5a24", "#0984e3", "#6c5ce7", "#a29bfe",
            "#feca57", "#1dd1a1", "#48dbfb", "#c8d6e5"
        ]
        color_index = 0
        for i in range(1, 15):
            if f"维度{i}" in node_name:
                color_index = (i - 1) % len(dimension_colors)
                break
        
        return {
            "symbolSize": 35,
            "itemStyle": {
                "color": dimension_colors[color_index],
                "borderColor": "#34495e",
                "borderWidth": 2
            },
            "label": {
                "fontSize": 11,
                "fontWeight": "normal",
                "color": "#2c3e50"
            }
        }


def _get_link_color(source_name: str, target_name: str) -> str:
    """根据连接的因子类型确定连线颜色"""
    # 高分因子相关的连线 - 红色系
    if "高分因子" in source_name or "高分因子" in target_name:
        return "#e74c3c"  # 深红色
    
    # 一般因子相关的连线 - 青色系
    elif "一般因子" in source_name or "一般因子" in target_name:
        return "#16a085"  # 深青色
    
    # 低分因子相关的连线 - 蓝色系
    elif "低分因子" in source_name or "低分因子" in target_name:
        return "#2980b9"  # 深蓝色
    
    # 维度之间的连线 - 灰色系
    else:
        return "#7f8c8d"  # 深灰色


def _get_node_color(node_name: str, categories: list) -> str:
    """根据节点名称和分类获取颜色"""
    color_map = {
        "高分因子": "#ff6b6b",
        "一般因子": "#4ecdc4", 
        "低分因子": "#45b7d1"
    }
    
    # 检查是否是因子节点
    for factor in ["高分因子", "一般因子", "低分因子"]:
        if factor in node_name:
            return color_map.get(factor, "#95a5a6")
    
    # 维度节点使用渐变色
    dimension_colors = [
        "#ff9ff3", "#54a0ff", "#5f27cd", "#00d2d3", "#ff9f43",
        "#10ac84", "#ee5a24", "#0984e3", "#6c5ce7", "#a29bfe",
        "#feca57", "#1dd1a1", "#48dbfb", "#c8d6e5"
    ]
    
    # 根据维度编号选择颜色
    for i in range(1, 15):
        if f"维度{i}" in node_name:
            return dimension_colors[(i-1) % len(dimension_colors)]
    
    return "#95a5a6"  # 默认颜色


def _get_echarts_library() -> str:
    """获取ECharts库路径，优先使用本地文件"""
    # 首先检查项目目录下的本地文件
    local_echarts = "echarts.min.js"
    if os.path.exists(local_echarts):
        print(f"[DEBUG] Using local ECharts library: {local_echarts}")
        return local_echarts
    
    # 然后检查/tmp目录下的文件
    tmp_echarts = "/tmp/echarts.min.js"
    if os.path.exists(tmp_echarts):
        print(f"[DEBUG] Using cached ECharts library: {tmp_echarts}")
        return tmp_echarts
    
    # 如果都没有，尝试下载到/tmp目录
    try:
        print(f"[DEBUG] Downloading ECharts library...")
        urllib.request.urlretrieve(
            "https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js",
            tmp_echarts
        )
        print(f"[DEBUG] ECharts library downloaded to: {tmp_echarts}")
        return tmp_echarts
    except Exception as e:
        print(f"[DEBUG] Failed to download ECharts library: {e}")
        # 使用备用CDN
        try:
            urllib.request.urlretrieve(
                "https://unpkg.com/echarts@5.4.3/dist/echarts.min.js",
                tmp_echarts
            )
            print(f"[DEBUG] ECharts library downloaded from backup CDN")
            return tmp_echarts
        except Exception as e2:
            print(f"[DEBUG] All CDN downloads failed: {e2}")
            return None


def _register_cjk_font():
    """注册中文字体"""
    try:
        pdfmetrics.registerFont(UnicodeCIDFont(DEFAULT_CJK_FONT))
    except Exception as e:
        print(f"Warning: Failed to register CJK font: {e}")


def _build_styles():
    """构建PDF样式"""
    _register_cjk_font()
    styles = getSampleStyleSheet()
    
    # 创建自定义样式
    custom_styles = {
        "TitleBig": ParagraphStyle(
            "TitleBig",
        parent=styles["Title"],
        fontName=DEFAULT_CJK_FONT,
        fontSize=26,
            spaceAfter=36,
            alignment=1,  # 居中
        ),
        "SubTitle": ParagraphStyle(
            "SubTitle",
        parent=styles["Heading2"],
        fontName=DEFAULT_CJK_FONT,
        fontSize=15,
            spaceAfter=16,
            textColor=colors.HexColor("#666666"),
        ),
        "SectionHeader": ParagraphStyle(
            "SectionHeader",
        parent=styles["Heading3"],
        fontName=DEFAULT_CJK_FONT,
        fontSize=14,
            spaceAfter=10,
            textColor=colors.HexColor("#2b4c7e"),
        ),
        "Body": ParagraphStyle(
            "Body",
            parent=styles["Normal"],
            fontName=DEFAULT_CJK_FONT,
            fontSize=10.5,
            spaceAfter=8,
            spaceBefore=2,
            leading=15,  # 行间距
            alignment=0,  # 左对齐
            leftIndent=0,
            rightIndent=0,
            firstLineIndent=0,
        ),
        "BodySmall": ParagraphStyle(
            "BodySmall",
            parent=styles["Normal"],
            fontName=DEFAULT_CJK_FONT,
            fontSize=9,
            spaceAfter=4,
            spaceBefore=1,
            leading=12.5,
            alignment=0,
            leftIndent=0,
            rightIndent=0,
            firstLineIndent=0,
        ),
        "BodyLarge": ParagraphStyle(
            "BodyLarge",
            parent=styles["Normal"],
            fontName=DEFAULT_CJK_FONT,
            fontSize=11,
            spaceAfter=10,
            spaceBefore=4,
            leading=16,
            alignment=0,
            leftIndent=0,
            rightIndent=0,
            firstLineIndent=0,
        ),
    }
    
    return custom_styles


def _draw_header_footer(canvas_obj, doc, title_text: str = "驱动力测评报告"):
    """绘制统一页眉与页脚（页码）。"""
    canvas_obj.saveState()
    # 页眉
    canvas_obj.setFont(DEFAULT_CJK_FONT, 9)
    canvas_obj.setFillColor(colors.HexColor("#7f8c8d"))
    canvas_obj.drawString(2 * cm, A4[1] - 1.5 * cm, title_text)
    # 页脚 - 页码
    page_num_text = f"第 {canvas_obj.getPageNumber()} 页"
    canvas_obj.drawRightString(A4[0] - 2 * cm, 1.2 * cm, page_num_text)
    canvas_obj.restoreState()


def _zebra_table_style(num_rows: int) -> list:
    """生成斑马纹表格样式（从第2行开始交替着色）。"""
    zebra = []
    for i in range(1, num_rows):
        if i % 2 == 1:
            zebra.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f9fbff")))
    return zebra


# 激励等级颜色映射
LEVEL_COLOR_MAP = {
    "强激励型": "#e74c3c",
    "较强激励型": "#f39c12",
    "一般激励型": "#3498db",
    "较弱激励型": "#7f8c8d",
    "低激励型": "#95a5a6",
}


def _color_for_level(level_text: str) -> str:
    # 精确命中优先
    if level_text in LEVEL_COLOR_MAP:
        return LEVEL_COLOR_MAP[level_text]
    # 再按长度降序做包含匹配，避免“较强激励型”被“强激励型”截断
    for key in sorted(LEVEL_COLOR_MAP.keys(), key=len, reverse=True):
        if key in level_text:
            return LEVEL_COLOR_MAP[key]
    return "#2c3e50"


def _highlight_text_by_levels(text: str, factor_level_map: Dict[str, str]) -> str:
    """将段落中的因子名与激励等级高亮：因子名加粗并按等级着色，激励等级加粗着色。
    针对上下文排除：
      - "自主权"后随"的工作设计方式"时不高亮
      - "竞争"后随"获得成就感"时不高亮
    """
    highlighted = text

    # 先用占位符整体替换激励等级（按长度降序），避免在已渲染HTML里再次命中短词
    level_order = sorted(LEVEL_COLOR_MAP.keys(), key=len, reverse=True)
    placeholder_map: Dict[str, str] = {}
    for level in level_order:
        token = f"__LVL_{uuid.uuid4().hex}__"
        placeholder_map[token] = f"<b><font color='{LEVEL_COLOR_MAP[level]}'>{level}</font></b>"
        highlighted = highlighted.replace(level, token)

    # 小节标题强调
    for key in ["结果分析：", "积极因素：", "消极因素：", "特殊说明:", "特殊说明：", "个人成长及学习推荐"]:
        highlighted = highlighted.replace(key, f"<b><font color='#2b4c7e'>{key}</font></b>")

    # 加粗强调
    for key in ["短期优化","推荐书籍","中油e学线上课程推荐","中油e学线上课程链接","推荐课程的简要内容","推荐线下课程及类型","推荐线下课程师资"]:
        highlighted = highlighted.replace(key, f"<b><font color='#2b4c7e'>{key}</font></b>")

    # 因子名高亮（仅高亮以"◇ 因子名："开头的部分）
    for factor, level in factor_level_map.items():
        if not factor:
            continue
        color = _color_for_level(level)

        # 只高亮以"◇ 因子名："开头的部分，不处理段落中间的内容
        pattern = r"◇ " + re.escape(factor) + r"[：:]"
        
        def _repl(m: re.Match) -> str:
            val = m.group(0)
            return f"<b><font color='{color}'>{val}</font></b>"

        highlighted = re.sub(pattern, _repl, highlighted)

    # 回填等级占位符
    for token, rendered in placeholder_map.items():
        highlighted = highlighted.replace(token, rendered)

    return highlighted


def _fetch_image_bytes(image_url: Optional[str], base_dir: str) -> Optional[bytes]:
    """获取图片字节数据，支持多种格式"""
    if not image_url:
        return None

    try:
        # 处理data:image格式
        if image_url.startswith("data:image/"):
            header, data = image_url.split(",", 1)
            return base64.b64decode(data)
        
        # 处理file://格式
        if image_url.startswith("file://"):
            file_path = image_url[7:]  # 移除file://前缀
            if not os.path.isabs(file_path):
                file_path = os.path.join(base_dir, file_path)
            with open(file_path, "rb") as f:
                return f.read()
        
        # 处理相对路径
        if not image_url.startswith(("http://", "https://")):
            file_path = os.path.join(base_dir, image_url)
            if os.path.exists(file_path):
                with open(file_path, "rb") as f:
                    return f.read()
        
        # 处理HTTP/HTTPS URL
        if image_url.startswith(("http://", "https://")):
            response = requests.get(image_url, timeout=10)
            response.raise_for_status()
            return response.content
        
        return None
    except Exception as e:
        print(f"Error fetching image: {e}")
        return None


def _render_chart_to_png_playwright(chart_html: str, width: int = 800, height: int = 600) -> Optional[bytes]:
    """使用playwright将图表HTML渲染为PNG"""
    try:
        print(f"[DEBUG] Starting playwright rendering, HTML length: {len(chart_html)}")
        
        with sync_playwright() as p:
            # 启动浏览器 - 添加更多配置选项
            browser = p.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-accelerated-2d-canvas',
                    '--no-first-run',
                    '--no-zygote',
                    '--disable-gpu',
                    '--disable-web-security',
                    '--disable-features=VizDisplayCompositor',
                    '--run-all-compositor-stages-before-draw',
                    '--disable-background-timer-throttling',
                    '--disable-backgrounding-occluded-windows',
                    '--disable-renderer-backgrounding'
                ]
            )
            page = browser.new_page()
            
            # 设置页面大小
            page.set_viewport_size({"width": width, "height": height})
            print(f"[DEBUG] Viewport set to {width}x{height}")
            
            # 加载HTML内容
            page.set_content(chart_html)
            print(f"[DEBUG] HTML content loaded")
            
            # 等待图表渲染完成
            page.wait_for_timeout(3000)  # 初始等待
            
            # 检查页面内容
            page_title = page.title()
            print(f"[DEBUG] Page title: {page_title}")
            
            # 等待ECharts初始化
            try:
                page.wait_for_function("() => window.echarts !== undefined", timeout=10000)
                print(f"[DEBUG] ECharts library loaded")
            except Exception as e:
                print(f"[DEBUG] Warning: ECharts library not loaded: {e}")
            
            # 等待图表元素出现
            try:
                page.wait_for_selector('canvas, svg', timeout=15000)
                print(f"[DEBUG] Chart elements found and loaded")
            except Exception as e:
                print(f"[DEBUG] Warning: Chart elements not found within timeout: {e}")
            
            # 再次等待确保图表完全渲染
            page.wait_for_timeout(3000)
            
            # 检查是否有图表元素
            chart_elements = page.query_selector_all('canvas, svg')
            print(f"[DEBUG] Found {len(chart_elements)} chart elements (canvas/svg)")
            
            # 如果仍然没有找到图表元素，尝试等待更长时间
            if len(chart_elements) == 0:
                print(f"[DEBUG] No chart elements found, waiting longer...")
                page.wait_for_timeout(5000)
                chart_elements = page.query_selector_all('canvas, svg')
                print(f"[DEBUG] After additional wait, found {len(chart_elements)} chart elements")
            
            # 截图
            screenshot_bytes = page.screenshot(type="png", full_page=True)
            print(f"[DEBUG] Screenshot taken, size: {len(screenshot_bytes)} bytes")
            
            # 保存调试用的HTML文件
            debug_html_path = f"/tmp/debug_chart_{uuid.uuid4().hex[:8]}.html"
            with open(debug_html_path, 'w', encoding='utf-8') as f:
                f.write(chart_html)
            print(f"[DEBUG] Debug HTML saved to: {debug_html_path}")
            
            # 保存调试用的PNG文件
            debug_png_path = f"/tmp/debug_chart_{uuid.uuid4().hex[:8]}.png"
            with open(debug_png_path, 'wb') as f:
                f.write(screenshot_bytes)
            print(f"[DEBUG] Debug PNG saved to: {debug_png_path}")
            
            browser.close()
            return screenshot_bytes
            
    except Exception as e:
        print(f"[ERROR] Error rendering chart to PNG with playwright: {e}")
        import traceback
        traceback.print_exc()
    return None


def _render_chart_to_png(chart_html: str, width: int = 800, height: int = 600) -> Optional[bytes]:
    """使用playwright将图表HTML渲染为PNG，带备用方案"""
    # 首先尝试playwright
    result = _render_chart_to_png_playwright(chart_html, width, height)
    
    if result and len(result) > 1000:  # 如果PNG大小合理
        print(f"[DEBUG] Playwright rendering successful")
        return result
    else:
        print(f"[DEBUG] Playwright rendering failed or produced small image, trying alternative method...")
        
        # 备用方案：直接保存HTML并返回一个占位符
        try:
            # 保存HTML文件
            debug_html_path = f"/tmp/fallback_chart_{uuid.uuid4().hex[:8]}.html"
            with open(debug_html_path, 'w', encoding='utf-8') as f:
                f.write(chart_html)
            print(f"[DEBUG] Fallback HTML saved to: {debug_html_path}")
            
            # 创建一个简单的占位符图片
            from reportlab.graphics.shapes import Drawing, Rect, String
            from reportlab.graphics import renderPM
            
            drawing = Drawing(width, height)
            drawing.add(Rect(0, 0, width, height, fillColor='white', strokeColor='black'))
            drawing.add(String(width//2, height//2, "Chart Loading...", textAnchor="middle"))
            
            # 渲染为PNG
            png_data = renderPM.drawToString(drawing, fmt='PNG')
            print(f"[DEBUG] Fallback placeholder created, size: {len(png_data)} bytes")
            return png_data
            
        except Exception as e:
            print(f"[ERROR] Fallback rendering also failed: {e}")
            return None


def _is_project_level_table(text: str) -> bool:
    """检测是否是项目等级表格"""
    lines = text.strip().split('\n')
    if len(lines) < 2:
        return False
    
    # 检查是否包含"项目"和"等级"列
    first_line = lines[0].strip()
    if "因子" in first_line and "等级" in first_line:
        return True
    
    # 检查是否包含制表符分隔的数据
    if '\t' in first_line and len(lines) > 1:
        return True
    
    return False


def _parse_project_level_table(text: str) -> Dict[str, str]:
    """解析“项目-得分-等级”表格，返回 {因子: 等级} 映射。"""
    lines = text.strip().split('\n')
    factor_to_level: Dict[str, str] = {}
    for idx, line in enumerate(lines):
        if not line.strip():
            continue
        if '\t' in line:
            parts = [e.strip() for e in line.split('\t')]
        else:
            parts = [e.strip() for e in line.split()]
        # 期望至少三列：项目/得分/等级
        if len(parts) >= 3:
            factor = parts[0]
            level = parts[2]
            # 跳过表头
            if factor in ["项目", "因子", "维度"]:
                continue
            factor_to_level[factor] = level
    return factor_to_level


def _render_project_level_table(story, text: str, styles):
    """渲染项目等级表格（等级按颜色映射着色）。"""
    lines = text.strip().split('\n')
    table_data = []
    for line in lines:
        if line.strip():
            if '\t' in line:
                parts = [e.strip() for e in line.split('\t')]
            else:
                parts = [e.strip() for e in line.split()]
            table_data.append(parts)

    if not table_data:
        return

    # 规范列数到3列（因子/得分/等级）
    normalized = []
    for row in table_data:
        if len(row) == 2:
            normalized.append([row[0], row[1], ""])  # 无等级
        else:
            normalized.append([row[0], row[1], row[2]])

    table = Table(normalized, colWidths=[4 * cm, 5 * cm, 5 * cm], hAlign="CENTER")
    styles_base = [
        ("FONTNAME", (0, 0), (-1, -1), DEFAULT_CJK_FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#2b4c7e")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dfe6ee")),
    ]

    # 等级列着色
    for i in range(1, len(normalized)):
        level_text = normalized[i][2] if len(normalized[i]) >= 3 else ""
        color_hex = _color_for_level(level_text)
        styles_base.append(("TEXTCOLOR", (2, i), (2, i), colors.HexColor(color_hex)))

    table.setStyle(TableStyle(styles_base + _zebra_table_style(len(normalized))))
    story.append(KeepTogether([table, Spacer(1, 0.3 * cm)]))


def _create_complete_html(chart_html: str) -> str:
    """创建完整的HTML页面，使用本地ECharts库"""
    # 获取ECharts库路径
    echarts_path = _get_echarts_library()
    
    if echarts_path and os.path.exists(echarts_path):
        # 读取本地ECharts库内容
        with open(echarts_path, 'r', encoding='utf-8') as f:
            echarts_content = f.read()
        print(f"[DEBUG] Using local ECharts library, size: {len(echarts_content)} bytes")
        
        complete_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Chart</title>
            <style>
                body {{
                    margin: 0;
                    padding: 20px;
                    font-family: Arial, sans-serif;
                }}
                #chart {{
                    width: 800px;
                    height: 600px;
                }}
            </style>
        </head>
        <body>
            <div id="chart"></div>
            <script>
                {echarts_content}
            </script>
            {chart_html}
            <script>
                // 确保图表在页面加载完成后渲染
                if (document.readyState === 'loading') {{
                    document.addEventListener('DOMContentLoaded', function() {{
                        console.log('DOM loaded, charts should render now');
                    }});
                }} else {{
                    console.log('DOM already loaded, charts should render now');
                }}
            </script>
        </body>
        </html>
        """
    else:
        # 备用方案：使用CDN
        print(f"[DEBUG] Using CDN fallback for ECharts library")
        complete_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Chart</title>
            <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
            <style>
                body {{
                    margin: 0;
                    padding: 20px;
                    font-family: Arial, sans-serif;
                }}
                #chart {{
                    width: 800px;
                    height: 600px;
                }}
            </style>
        </head>
        <body>
            <div id="chart"></div>
            {chart_html}
            <script>
                // 确保图表在页面加载完成后渲染
                if (document.readyState === 'loading') {{
                    document.addEventListener('DOMContentLoaded', function() {{
                        console.log('DOM loaded, charts should render now');
                    }});
                }} else {{
                    console.log('DOM already loaded, charts should render now');
                }}
            </script>
        </body>
        </html>
        """
    
    return complete_html


def _create_radar_chart_pyecharts(option: Dict[str, Any]) -> Optional[bytes]:
    """使用pyecharts创建雷达图并转换为PNG"""
    try:
        print(f"[DEBUG] Starting pyecharts radar chart generation...")
        
        # 提取数据
        title_opt = option.get("title", {})
        main_title = title_opt.get("text", "雷达图")
        sub_title = title_opt.get("subtext", "")

        polar = option.get("polar") or option.get("radar") or []
        if not polar:
            print(f"[DEBUG] No polar/radar config found")
            return None
        first = polar[0]
        indicators = first.get("indicator", [])

        series = option.get("series", [])
        if not series:
            print(f"[DEBUG] No series config found")
            return None
        first_series = series[0]
        data_items = first_series.get("data", [])

        if not data_items:
            print(f"[DEBUG] No data items found")
            return None

        print(f"[DEBUG] Creating 14-factor radar chart with {len(indicators)} indicators")
        print(f"[DEBUG] Found {len(data_items)} data series: {[item.get('name', 'Unknown') for item in data_items]}")

        # 构建pyecharts雷达图
        radar = (
            Radar(init_opts=opts.InitOpts(
                width="800px",
                height="600px",
            theme=ThemeType.LIGHT
        ))
            .add_schema(
                schema=[
                    opts.RadarIndicatorItem(name=indicator.get("text", ""), max_=indicator.get("max", 100))
                    for indicator in indicators
                ],
                splitarea_opt=opts.SplitAreaOpts(
                    is_show=True, areastyle_opts=opts.AreaStyleOpts(opacity=0.1)
                ),
                textstyle_opts=opts.TextStyleOpts(color="#333"),
            )
        )
        
        # 添加多个数据系列
        colors = ["#5470c6", "#fac858", "#91cc75", "#ee6666", "#73c0de", "#3ba272", "#fc8452", "#9a60b4"]
        for i, data_item in enumerate(data_items):
            values = data_item.get("value", [])
            name = data_item.get("name", f"数据{i+1}")
            color = colors[i % len(colors)]
            
            radar.add(
                series_name=name,
                data=[values],
                areastyle_opts=opts.AreaStyleOpts(opacity=0.3),
                linestyle_opts=opts.LineStyleOpts(color=color, width=2),
            )

        # 设置全局选项
        radar.set_global_opts(
            title_opts=opts.TitleOpts(
                title=main_title,
                subtitle=sub_title,
                title_textstyle_opts=opts.TextStyleOpts(font_size=16),
                subtitle_textstyle_opts=opts.TextStyleOpts(font_size=12),
            ),
            legend_opts=opts.LegendOpts(
                is_show=True,
                type_="scroll",
                selected_mode="multiple",
                pos_left="center",
                pos_top="bottom"
            ),
            toolbox_opts=opts.ToolboxOpts(
                is_show=True,
                feature={
                    "mark": {"is_show": True},
                    "dataView": {"is_show": True, "readOnly": False},
                    "restore": {"is_show": True},
                    "saveAsImage": {"is_show": True}
                }
            ),
            tooltip_opts=opts.TooltipOpts(trigger="axis")
        )
        
        # 渲染为HTML片段
        chart_html = radar.render_embed()
        print(f"[DEBUG] Radar chart HTML generated, length: {len(chart_html)}")
        
        # 创建完整的HTML页面（包含本地ECharts库）
        complete_html = _create_complete_html(chart_html)
        print(f"[DEBUG] Complete HTML generated, length: {len(complete_html)}")
        
        # 保存HTML到文件用于调试
        debug_html_path = f"/tmp/radar_chart_{uuid.uuid4().hex[:8]}.html"
        with open(debug_html_path, 'w', encoding='utf-8') as f:
            f.write(complete_html)
        print(f"[DEBUG] Radar chart HTML saved to: {debug_html_path}")
        
        # 转换为PNG
        png_bytes = _render_chart_to_png(complete_html, 800, 600)
        
        if png_bytes:
            print(f"[DEBUG] PyECharts radar chart PNG created successfully")
            return png_bytes
        else:
            print(f"[DEBUG] Failed to render radar chart to PNG")
        return None

    except Exception as e:
        print(f"[DEBUG] PyECharts radar chart generation failed: {e}")
        return None


def _create_chord_chart_pyecharts(option: Dict[str, Any]) -> Optional[bytes]:
    """使用pyecharts创建高低分成像对比图（真正的弦图）并转换为PNG"""
    try:
        print(f"[DEBUG] Starting pyecharts chord chart generation...")
        
        # 提取数据
        title_opt = option.get("title", {})
        main_title = title_opt.get("text", "")
        sub_title = title_opt.get("subtext", "")

        nodes = option.get("nodes", [])
        links = option.get("links", [])
        categories = option.get("categories", [])

        if not nodes or not links:
            print(f"[DEBUG] No nodes or links config found")
            return None

        print(f"[DEBUG] Creating chord chart with {len(nodes)} nodes, {len(links)} links, {len(categories)} categories")

        # 为维度（非"因子"）节点提供稳定的不同颜色
        dim_palette = [
            "#ff9ff3", "#54a0ff", "#5f27cd", "#00d2d3", "#ff9f43",
            "#10ac84", "#ee5a24", "#0984e3", "#6c5ce7", "#a29bfe",
            "#feca57", "#1dd1a1", "#48dbfb", "#c8d6e5"
        ]
        def _dim_color_for_name(name: str) -> str:
            idx = sum(ord(c) for c in name) % len(dim_palette)
            return dim_palette[idx]

        # 创建节点映射字典
        node_map = {node.get("name", ""): str(i) for i, node in enumerate(nodes)}
        
        # 组装分类：原有因子分类 + 每个"非因子"节点一个独立的维度分类（用于在 legend 中展示维度含义）
        factor_category_names = [c.get("name", "") for c in categories]
        dim_names = [n.get("name", "") for n in nodes if "因子" not in n.get("name", "")]
        extended_categories = [
            {"name": cat_name, "itemStyle": {"color": _get_node_style(cat_name)["itemStyle"]["color"]}} 
            for cat_name in factor_category_names
        ] + [
            {"name": dn, "itemStyle": {"color": _dim_color_for_name(dn)}} 
            for dn in dim_names
        ]
        # 为维度类别建立索引映射
        dim_category_start_index = len(factor_category_names)
        dim_index_map = {name: (dim_category_start_index + i) for i, name in enumerate(dim_names)}
        factor_index_map = {name: i for i, name in enumerate(factor_category_names)}

        # 构建pyecharts弦图（使用Graph + circular布局）
        graph = (
            Graph(init_opts=opts.InitOpts(
                width="900px",
                height="700px",
            theme=ThemeType.LIGHT
        ))
            .add(
                "高低分因子对比",
                nodes=[
                    (lambda n, idx: {
                        "id": str(idx),
                        "name": n,
                        "symbolSize": _get_node_style(n)["symbolSize"],
                        "category": (
                            dim_index_map.get(n, dim_category_start_index) if ("因子" not in n)
                            else factor_index_map.get(n, 0)
                        ),
                        "value": 1,
                        "itemStyle": (
                            {"color": _dim_color_for_name(n), "borderColor": "#34495e", "borderWidth": 2}
                            if ("因子" not in n) else _get_node_style(n)["itemStyle"]
                        ),
                        "label": _get_node_style(n)["label"]
                    })(node.get("name", ""), i)
                    for i, node in enumerate(nodes)
                ],
                links=[
                    {
                        "id": str(i),
                        "source": node_map.get(link.get("source", ""), ""),
                        "target": node_map.get(link.get("target", ""), ""),
                        "value": link.get("weight", 1),
                        "lineStyle": {
                            "color": _get_link_color(link.get("source", ""), link.get("target", "")),
                            "width": 10,  # 加粗线宽
                            "opacity": 0.8,
                            "curveness": 0.4
                        },
                        "label": {
                            "show": False
                        }
                    }
                    for i, link in enumerate(links)
                ],
                categories=extended_categories,
            layout="circular",
                is_rotate_label=True,
                repulsion=6000,
            is_draggable=True,
            symbol="circle",
                linestyle_opts=opts.LineStyleOpts(
                    curve=0.4, 
                    opacity=0.8
                ),
            label_opts=opts.LabelOpts(
                position="right",
                    font_size=12,
                    rotate=True,
                    color="#2c3e50",
                    font_weight="bold"
            ),
                emphasis_opts=opts.EmphasisOpts(
                    focus="adjacency"
            )
        )
            .set_global_opts(
            title_opts=opts.TitleOpts(
                title=main_title,
                subtitle=sub_title,
                title_textstyle_opts=opts.TextStyleOpts(
                        font_size=20,
                        font_weight="bold",
                        color="#2c3e50"
                ),
                subtitle_textstyle_opts=opts.TextStyleOpts(
                    font_size=14,
                        color="#7f8c8d"
                    ),
                    pos_left="center",
                    pos_top="5%"
            ),
            legend_opts=opts.LegendOpts(
                    type_="scroll",
                    orient="vertical",
                    pos_left="5%",
                    pos_top="15%",
                    selected_mode="multiple",
                    item_width=20,
                    item_height=15,
                    textstyle_opts=opts.TextStyleOpts(
                        font_size=12,
                        color="#2c3e50"
                    )
                ),
                toolbox_opts=opts.ToolboxOpts(
                    is_show=True,
                    pos_right="5%",
                    pos_top="5%",
                    feature={
                        "restore": {
                            "is_show": True,
                            "title": "还原"
                        },
                        "magicType": {
                            "is_show": True, 
                            "type": ["force", "chord"],
                            "title": {
                                "force": "力导向布局",
                                "chord": "弦图布局"
                            }
                        },
                        "saveAsImage": {
                            "is_show": True,
                            "title": "保存为图片",
                            "type": "png",
                            "name": "和弦关系图"
                        }
                    }
            ),
            tooltip_opts=opts.TooltipOpts(
                trigger="item",
                    textstyle_opts=opts.TextStyleOpts(
                        color="#2c3e50",
                        font_size=12
                    ),
                    formatter="""
                    function (params) {
                        if (params.dataType === 'edge') {
                            return '<div style="padding: 8px;">' +
                                   '<div style="font-weight: bold; color: #2c3e50; margin-bottom: 4px;">' +
                                   '连接关系' +
                                   '</div>' +
                                   '<div style="color: #7f8c8d;">' +
                                   params.data.source + ' → ' + params.data.target +
                                   '</div>' +
                                   '<div style="color: #e74c3c; font-weight: bold;">' +
                                   '权重: ' + params.data.value +
                                   '</div>' +
                                   '</div>';
                        } else {
                            return '<div style="padding: 8px;">' +
                                   '<div style="font-weight: bold; color: #2c3e50; margin-bottom: 4px;">' +
                                   '节点信息' +
                                   '</div>' +
                                   '<div style="color: #7f8c8d;">' +
                                   '名称: ' + params.data.name +
                                   '</div>' +
                                   '<div style="color: #7f8c8d;">' +
                                   '分类: ' + params.data.category +
                                   '</div>' +
                                   '</div>';
                        }
                    }
                    """
                )
            )
        )
        
        # 渲染为HTML片段
        chart_html = graph.render_embed()
        print(f"[DEBUG] Chord chart HTML generated, length: {len(chart_html)}")
        
        # 创建完整的HTML页面（包含本地ECharts库）
        complete_html = _create_complete_html(chart_html)
        print(f"[DEBUG] Complete HTML generated, length: {len(complete_html)}")
        
        # 保存HTML到文件用于调试
        debug_html_path = f"/tmp/chord_chart_{uuid.uuid4().hex[:8]}.html"
        with open(debug_html_path, 'w', encoding='utf-8') as f:
            f.write(complete_html)
        print(f"[DEBUG] Chord chart HTML saved to: {debug_html_path}")
        
        # 转换为PNG
        png_bytes = _render_chart_to_png(complete_html, 800, 600)
        
        if png_bytes:
            print(f"[DEBUG] PyECharts chord chart PNG created successfully")
            return png_bytes
        else:
            print(f"[DEBUG] Failed to render chord chart to PNG")
        return None

    except Exception as e:
        print(f"[DEBUG] PyECharts chord chart generation failed: {e}")
        return None


# def _create_evaluation_chord_chart_pyecharts(option: Dict[str, Any]) -> Optional[bytes]:
#     """使用pyecharts创建测评关系图并转换为PNG"""
#     try:
#         print(f"[DEBUG] Starting pyecharts evaluation chord chart generation...")
        
#         # 提取数据
#         title_opt = option.get("title", {})
#         main_title = title_opt.get("text", "高低分因子成像")
        
#         series = option.get("series", [])
#         if not series:
#             print(f"[DEBUG] No series config found")
#             return None
            
#         first_series = series[0]
#         nodes = first_series.get("nodes", [])
#         links = first_series.get("links", [])
        
#         if not nodes or not links:
#             print(f"[DEBUG] No nodes or links config found")
#             return None

#         print(f"[DEBUG] Creating evaluation chord chart with {len(nodes)} nodes, {len(links)} links")

#         # 分离维度节点和因子节点
#         dimension_nodes = [node for node in nodes if "维度" in node.get("name", "")]
#         factor_nodes = [node for node in nodes if "因子" in node.get("name", "")]
        
#         # 构建节点数据
#         graph_nodes = []
#         categories = []
        
#         # 添加维度节点
#         for i, node in enumerate(dimension_nodes):
#             graph_nodes.append(
#                 opts.GraphNode(
#                     name=node.get("name", ""),
#                     symbol_size=40,
#                     category=0,  # 维度类别
#                 )
#             )
        
#         # 添加因子节点
#         factor_colors = {
#             "高分因子": "#2E8B57",  # 绿色
#             "一般因子": "#DAA520",  # 金黄色
#             "低分因子": "#DC143C",  # 红色
#         }
        
#         for i, node in enumerate(factor_nodes):
#             node_name = node.get("name", "")
#             color = factor_colors.get(node_name, "#4682B4")
#             graph_nodes.append(
#                 opts.GraphNode(
#                     name=node_name,
#                     symbol_size=60,
#                     category=1,  # 因子类别
#                 )
#             )
        
#         # 添加类别
#         categories = [
#             opts.GraphCategory(name="维度"),
#             opts.GraphCategory(name="因子"),
#         ]
        
#         # 构建pyecharts关系图
#         graph = (
#             Graph(init_opts=opts.InitOpts(
#                 width="800px",
#                 height="600px",
#                 theme=ThemeType.LIGHT
#             ))
#             .add(
#                 "",
#             nodes=graph_nodes,
#                 links=[
#                     opts.GraphLink(
#                         source=link.get("source", ""),
#                         target=link.get("target", ""),
#                         value=link.get("weight", 1),
#             linestyle_opts=opts.LineStyleOpts(
#                             width=link.get("weight", 1) * 3,
#                             color="#FF8C00" if "效力" in link.get("name", "") else "#4682B4"
#                         )
#                     )
#                     for link in links
#                 ],
#                 categories=categories,
#                 repulsion=8000,
#                 is_draggable=True,
#                 symbol="circle",
#                 linestyle_opts=opts.LineStyleOpts(color="source", curve=0.3),
#                 label_opts=opts.LabelOpts(is_show=True, position="right", font_size=10),
#                 edge_symbol=["", "arrow"],
#                 edge_symbol_size=[4, 8],
#             )
#             .set_global_opts(
#             title_opts=opts.TitleOpts(
#                 title=main_title,
#                 subtitle="驱动力测评报告",
#                     title_textstyle_opts=opts.TextStyleOpts(font_size=18),
#                     subtitle_textstyle_opts=opts.TextStyleOpts(font_size=14),
#                 ),
#                 legend_opts=opts.LegendOpts(is_show=True, pos_left="right", pos_top="middle"),
#             )
#         )
        
#         # 渲染为HTML片段
#         chart_html = graph.render_embed()
#         print(f"[DEBUG] Evaluation chord chart HTML generated, length: {len(chart_html)}")
        
#         # 创建完整的HTML页面（包含本地ECharts库）
#         complete_html = _create_complete_html(chart_html)
#         print(f"[DEBUG] Complete HTML generated, length: {len(complete_html)}")
        
#         # 保存HTML到文件用于调试
#         debug_html_path = f"/tmp/eval_chord_chart_{uuid.uuid4().hex[:8]}.html"
#         with open(debug_html_path, 'w', encoding='utf-8') as f:
#             f.write(complete_html)
#         print(f"[DEBUG] Evaluation chord chart HTML saved to: {debug_html_path}")
        
#         # 转换为PNG
#         png_bytes = _render_chart_to_png(complete_html, 800, 600)
        
#         if png_bytes:
#             print(f"[DEBUG] PyECharts evaluation chord chart PNG created successfully")
#             return png_bytes
#         else:
#             print(f"[DEBUG] Failed to render evaluation chord chart to PNG")
#         return None

#     except Exception as e:
#         print(f"[DEBUG] PyECharts evaluation chord chart generation failed: {e}")
#         return None


def render_pdf(base_dir: str, title: str, subtitle: Optional[str], name: Optional[str], review_text, analysis_text: Optional[str], scores: List[ScoreItem], grades, image_url: Optional[str], radar_option: Optional[Dict[str, Any]] = None, chord_option: Optional[Dict[str, Any]] = None, evaluation_chord_option: Optional[Dict[str, Any]] = None) -> str:
    """使用pyecharts和playwright渲染PDF"""
    styles = _build_styles()
    output_dir = ensure_output_dir(base_dir)

    filename = f"report_{uuid.uuid4().hex[:12]}.pdf"
    output_path = os.path.join(output_dir, filename)

    story = []

    # 标题部分
    story.append(Paragraph(title, styles["TitleBig"]))
    if subtitle:
        # 说明部分
        story.append(Paragraph(subtitle, styles["SubTitle"]))
        # story.append(Paragraph("说明", styles["SectionHeader"]))
        story.append(Paragraph("本报告基于自动化服务生成。已完成自动化PDF生成开发，兼容文本和图表样式的内容和图表的渲染。", styles["BodySmall"]))

    story.append(Paragraph(f"报告日期：{report_date}", styles["BodySmall"]))        
        


    story.append(Paragraph("驱动力测评简介", styles["SectionHeader"]))
        # 处理测评人信息，支持换行
    if name:
        # story.append(Spacer(1, 0.5 * cm))
        para_list = name.split("\n")
        # 根据解析到的因子等级映射进行关键字高亮
        for para in para_list:
            story.append(Paragraph(para, styles["Body"]))

    
    # 综合分析
    story.append(Paragraph("综合分析", styles["SectionHeader"]))

    # 分数表格
    if scores:
        table_data = [["项目", "分数"]]
        for item in scores:
            table_data.append([item.label, f"{item.score:.2f}"])
        table = Table(table_data, colWidths=[10 * cm, 4 * cm], hAlign="CENTER")
        base_style = [
            ("FONTNAME", (0, 0), (-1, -1), DEFAULT_CJK_FONT),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#2b4c7e")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dfe6ee")),
        ]
        table.setStyle(TableStyle(base_style + _zebra_table_style(len(table_data))))
        story.append(KeepTogether([table, Spacer(1, 0.5 * cm)]))


    # # 图片部分，暂时未使用
    # img_bytes = _fetch_image_bytes(image_url, base_dir)
    # if img_bytes:
    #     try:
    #         img_stream = io.BytesIO(img_bytes)
    #         img = Image(img_stream)
    #         img.hAlign = "CENTER"
    #         img._restrictSize(16 * cm, 8 * cm)
    #         story.append(KeepTogether([img, Spacer(1, 0.5 * cm)]))
    #     except Exception as e:
    #         print(f"Error adding image: {e}")


    # 雷达图部分
    if radar_option:
        print(f"[DEBUG] Processing radar_option with pyecharts...")
        radar_png = _create_radar_chart_pyecharts(radar_option)
        if radar_png:
            try:
                # print(f"[DEBUG] Radar PNG size: {len(radar_png)} bytes")
                # img_stream = io.BytesIO(radar_png)
                # img = Image(img_stream)
                # img.hAlign = "CENTER"
                # img._restrictSize(16 * cm, 12 * cm)
                # story.append(KeepTogether([img, Spacer(1, 0.5 * cm)]))
                # print(f"[DEBUG] PyECharts radar chart inserted into PDF")
                
                
                
                # print(f"[DEBUG] Radar PNG size: {len(radar_png)} bytes")
                from PIL import Image as PILImage  # 用于图像处理
                from reportlab.platypus import Image as RLImage  # ✅ 正确导入！
            
                # Step 1: 用 PIL 打开图像
                img_stream = io.BytesIO(radar_png)
                pil_img = PILImage.open(img_stream)

                # Step 2: 裁剪下半部分（保留下半半）
                width, height = pil_img.size
                # 定义裁剪区域：(left, upper, right, lower)
                # 下半部分：从 height//2 到 height
                cropped_img = pil_img.crop((0, height // 2, width, height))

                # Step 3: 将裁剪后的图像写回 BytesIO
                output_buffer = io.BytesIO()
                cropped_img.save(output_buffer, format=pil_img.format or 'PNG')
                output_buffer.seek(0)

                # Step 4: 用 reportlab 的 Image 加载裁剪后的图像
                img = RLImage(output_buffer)
                img.hAlign = "CENTER"
                img._restrictSize(16 * cm, 12 * cm)  # 注意：裁剪后高度减半，可能需要调整 max height
                story.append(KeepTogether([img, Spacer(1, 0.5 * cm)]))
                print(f"[DEBUG] Cropped radar chart inserted into PDF")
            except Exception as e:
                print(f"[DEBUG] Failed to insert radar chart: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"[DEBUG] Radar chart not created")

    if review_text:
        para_list = review_text.split("\n")
        # 根据解析到的因子等级映射进行关键字高亮
        for para in para_list:
            story.append(Paragraph(para, styles["Body"]))


    # 和弦图部分
    story.append(Paragraph("高低分因子成像", styles["SectionHeader"])) 
    if chord_option:
        print(f"[DEBUG] Processing chord_option with pyecharts...")
        chord_png = _create_chord_chart_pyecharts(chord_option)
        if chord_png:
            try:
                print(f"[DEBUG] Chord PNG size: {len(chord_png)} bytes")
                
                # Step 1: 用 PIL 打开图像
                pil_img = PILImage.open(io.BytesIO(chord_png))
                width, height = pil_img.size

                # Step 2: 裁剪下半部分
                cropped_img = pil_img.crop((0, height // 2.3, width, height))

                # Step 3: 转回 BytesIO
                output_buffer = io.BytesIO()
                cropped_img.save(output_buffer, format='PNG')
                output_buffer.seek(0)

                # Step 4: 使用 reportlab.platypus.Image（注意不是 lib.utils.Image！）
                img = RLImage(output_buffer)
                img.hAlign = "CENTER"
                img._restrictSize(16 * cm, 12 * cm)
                story.append(KeepTogether([img, Spacer(1, 0.5 * cm)]))
                print(f"[DEBUG] Cropped (bottom half) PyECharts chord chart inserted into PDF")
            except Exception as e:
                print(f"[DEBUG] Failed to insert chord chart: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"[DEBUG] Chord chart not created")

    # # 章节分页，提升可读性
    # story.append(PageBreak())
    

    # 因子分析
    story.append(Paragraph("因子分析", styles["SectionHeader"]))  
    
    # 处理分析文本，确保正确换行
    if analysis_text:            
        # 按段落分割文本，处理多种分割符
        paragraphs = []
        # 先按双换行符分割
        for para in analysis_text.strip().split('\n\n'):
            if para.strip():
                # 检查是否包含单换行符，如果有则保留换行
                if '\n' in para:
                    # 包含换行符的段落，直接使用
                    paragraphs.append(para.strip())
                else:
                    # 不包含换行符的段落，按单换行符分割
                    sub_paras = para.split('\n')
                    for sub_para in sub_paras:
                        if sub_para.strip():
                            paragraphs.append(sub_para.strip())
        
        # 如果存在“项目等级表格”，先提取因子-等级映射
        factor_level_map: Dict[str, str] = {}
        for para in paragraphs:
            if _is_project_level_table(para):
                try:
                    factor_level_map.update(_parse_project_level_table(para))
                except Exception:
                    pass

        # 渲染段落
        for i, para in enumerate(paragraphs):
            if para.strip():
                # 检查是否是项目等级表格
                if _is_project_level_table(para):
                    # 渲染为表格
                    _render_project_level_table(story, para, styles)
                else:
                    # 保留换行符，使用<br/>标签
                    # 将单换行符替换为HTML换行标签
                    clean_para = para.replace('\n', '<br/>')
                    # 根据解析到的因子等级映射进行关键字高亮
                    clean_para = _highlight_text_by_levels(clean_para, factor_level_map)
                    
                    # 根据内容类型选择样式
                    if clean_para.startswith('◇') or clean_para.startswith('*注：') or clean_para.startswith('《'):
                        # 特殊格式使用小字体
                        story.append(Paragraph(clean_para, styles["BodySmall"]))
                    elif clean_para.startswith('高大禹') or clean_para.startswith('驱动力测评') or clean_para.startswith('综合分析') or clean_para.startswith('测评人'):
                        # 重要信息使用大字体
                        story.append(Paragraph(clean_para, styles["BodyLarge"]))
                    else:
                        # 普通段落使用标准字体
                        story.append(Paragraph(clean_para, styles["Body"]))
                
                # 段落间距
                if i < len(paragraphs) - 1:  # 不是最后一个段落
                    story.append(Spacer(1, 0.18 * cm))




    # 生成PDF
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.2 * cm,
        title=title,
    )
    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_header_footer(c, d, title),
        onLaterPages=lambda c, d: _draw_header_footer(c, d, title),
    )

    return filename


def main(grades, times):
    
    try:
        from app_hr_agent.grades_score_drive import main as grades_score_drive_main
    except:
        from .app_hr_agent.grades_score_drive import main as grades_score_drive_main

    return_data = grades_score_drive_main(grades)
    # print("return_data: ", return_data)
    
    report_text = return_data["report_text"]
    dimensions_score = return_data["dimensions_score"]
    pattern_str = return_data["pattern_str"]
    
    times_text = "测评作答时间：" + f"{float(times)/60:.1f}" + "分钟"
    # 可信度判定：C（3分）出现超过一半为“不可信”，否则“可信”
    c_count = grades.count(3)  # 假设1=A, 2=B, 3=C, 4=D, 5=E，且C=3
    truthful_text = "测评结果可信度：" + ("可信" if (c_count != len(grades) and times > len(grades))*2 else "可信度较低(作答速度过快)")
    
    person_info = f"""驱动力是指个体在工作场景中所重视的激励要素，这类要素对个体在工作执行、人际交往等方面的决策选择具有显著影响。对于不同个体而言，同一激励要素所能产生的激励效能存在差异。
通过驱动力测评，能够明确个体的核心激励因素与重要激励因素。当个体的核心/重要激励因素与企业所提供的支持相匹配时，个体往往会展现出积极愉悦的状态，工作成效更为显著，且更倾向于在企业内实现长期留存与发展。

"""

    # 综合分析
    review_text = f"""{pattern_str}\n
◇ {times_text}
◇ {truthful_text}
"""
    
    analysis_text = f"""{report_text}
    
特殊说明:

以下说明与本测评报告正文一起构成本测评报告不可分割的统一整体：

◇ 本测评报告基于测评者的作者情况而获得，结果代表的是测评者的自我觉知。在解释这些数据时应当考虑到问卷分值中的主观因素。
◇ 本报告由系统自动生成，并不保证该报告未经修改。
◇ 本测评报告正文内容可能引发的与任何第三人之间或冲突，本测评机构不承担任何法律责任。本测评机构亦不在此类纠纷或冲突中充当证人、调停人或其它形式之参与人。
◇ 本测评报告不得用于非法之目的，本测评机构不承担任何由此而发生或可能发生的法律责任。
◇ 本报告所包含的内容应为保密信息，因此应收到妥善保存。一般情况下，本报告的有效期为18到24个月。如果测评者的生活或工作发生了重大变化，建议重新完成测评。
当本测评报告打印、持有、出具、展示或以其它任何形式使用时，即表明本测评报告之持有人或接触人已审读、理解并同意以上各条款之规定。
最终解释权归测评研发部门所有。    
"""


    # 测试数据
    ## lader data
    indicators = [{"text": k, "max": 10} for k in dimensions_score.keys()]
        
    values = list(dimensions_score.values())
    scores_sum = sum(values)
    
    
    nodes = [{"name": k} for k in dimensions_score.keys()]
    links = [{"target": "低分因子" if v <3 else "高分因子" if v >7 else "一般因子", "source": k, "weight": 1} for k,v in dimensions_score.items()] # TODO 待修改
    # 待加入推课
        
    test_data = {
        "title": "驱动力测评报告",
        "subtitle": "",
        "name": person_info, # 驱动力测评报告简介
        "review_text": review_text,
        "analysis_text": analysis_text,
        "scores": [{"label": "个人总评分", "score": scores_sum}],        
        "radar_option": {
            "title": {"text": "雷达图", "subtext": "因子雷达图"},
            "tooltip": {"trigger": "axis"},
            "legend": {"x": "center", "data": ["A", "B"]},
            "toolbox": {
                "show": True,
                "feature": {
                    "mark": {"show": True},
                    "dataView": {"show": True, "readOnly": False},
                    "restore": {"show": True},
                    "saveAsImage": {"show": True}
                }
            },
            "calculable": True,
            "polar": [{
                "indicator": indicators,
                "radius": 130
            }],
            "series": [{
                "name": "图例",
                "type": "radar",
                "itemStyle": {
                    "normal": {
                        "areaStyle": {
                            "type": "default"
                        }
                    }
                },
                "data": [
                    {"value": values, "name": "测评得分"},
                    {"value": [
                        5,
                        5,
                        5,
                        5,
                        5,
                        5,
                        5,
                        5,
                        6,
                        6,
                        6,
                        5,
                        5,
                        5], "name": "群组均值"}
                ]
            }]
        },
        "chord_option": {
            # "title": {"text": "", "x": "left", "y": "bottom"},
            "tooltip": {
                "trigger": "item",
                "formatter": "function (params) { if (params.indicator2) { return params.indicator2 + ' ' + params.name + ' ' + params.indicator; } else { return params.name; } }"
            },
            "toolbox": {
                "show": True,
                "feature": {
                    "restore": {"show": True},
                    "magicType": {"show": True, "type": ["force", "chord"]},
                    "saveAsImage": {"show": True}
                }
            },
            "legend": {"x": "left", "data": ["高分因子", "一般因子", "低分因子", "维度"]},
                "nodes": nodes + [{"name": "高分因子"},
                    {"name": "一般因子"},
                    {"name": "低分因子"}
                ],
                "links": links,
            "categories": [
                {"name": "高分因子"},
                {"name": "一般因子"},
                {"name": "低分因子"}
                ]
        },
        # evaluation_chord_option 已移除，因为无法正常显示
    }
    
    # 转换scores_sum为ScoreItem对象
    scores_sum = [ScoreItem(label=item["label"], score=item["score"]) for item in test_data["scores"]]
    
    # 生成PDF
    print("开始生成PyECharts测试PDF...")
    try:
        filename = render_pdf(
            base_dir=".",
            title=test_data["title"],
            subtitle=test_data["subtitle"],
            name=test_data["name"], # 驱动力测评报告简介
            review_text=test_data["review_text"],
            analysis_text=test_data["analysis_text"],
            scores=scores_sum,
            grades=grades,
            image_url=None,
            radar_option=test_data["radar_option"],
            chord_option=test_data["chord_option"],
            evaluation_chord_option=None  # 已移除，因为无法正常显示
        )
        print(f"✅ PDF生成成功: {filename}")
        print(f"📁 文件位置: static/{filename}")
        
        # 检查文件是否存在
        import os
        full_path = os.path.join("static", filename)
        if os.path.exists(full_path):
            file_size = os.path.getsize(full_path)
            print(f"📊 文件大小: {file_size} bytes")
        else:
            print("❌ 文件未找到")
        return filename
    except Exception as e:
        print(f"❌ PDF生成失败: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    """测试主函数"""    
    grades = [1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5,5,5,1,2,3,4,5,5,5,5]
    times = 80
    # TODO
    # 测评人在充实感、成长发展、挑战等因子的得分上明显超过测评群组均值，在自主权、帮助客户等因子的得分略低于测评群组均值，需关注。
    #     综合分析
    # 个人总评分：110     
    main(grades, times)