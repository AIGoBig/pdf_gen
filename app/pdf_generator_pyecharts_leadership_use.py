import os
import uuid
import base64
import datetime
import urllib.request
import re
import tempfile
import stat
import io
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
from pyecharts.charts import Radar, Graph, Pie
from pyecharts.globals import ThemeType

# Playwright imports
from playwright.sync_api import sync_playwright

BOOK_URL_BASE = "https://kdrnzhjmzyue.jla.petrotech.cnpc/pdf_review/"

OUTPUT_DIR_NAME = "static"
DEFAULT_CJK_FONT = "STSong-Light"

# 页眉 Logo（中国石油）路径，可根据实际文件名调整
# 默认假定 Logo 文件位于项目根目录下的 static 目录中
#LOGO_PATH = os.path.join(OUTPUT_DIR_NAME, "cnpc_logo.png")
LOGO_PATH = os.path.join(OUTPUT_DIR_NAME, "")

# Playwright Chromium 路径
CHROMIUM_EXECUTABLE_PATH = os.environ.get("CHROMIUM_EXECUTABLE_PATH", None) # on mac
if not CHROMIUM_EXECUTABLE_PATH:
    CHROMIUM_EXECUTABLE_PATH="/home/devbox/project/chromium-linux/chrome-linux/chrome" # on devbox linux
    print("[DEBUG] CHROMIUM_EXECUTABLE_PATH is not set, using default path")
else:
    print("[DEBUG] CHROMIUM_EXECUTABLE_PATH is set to: ", CHROMIUM_EXECUTABLE_PATH)

def _ensure_chromium_permissions():
    """Ensure chromium and its crashpad handler have executable permissions."""
    if not CHROMIUM_EXECUTABLE_PATH or not os.path.exists(CHROMIUM_EXECUTABLE_PATH):
        return
        
    try:
        # 1. Ensure 'chrome' binary is executable
        if not os.access(CHROMIUM_EXECUTABLE_PATH, os.X_OK):
            print(f"[DEBUG] Setting executable permission for Chromium: {CHROMIUM_EXECUTABLE_PATH}")
            st = os.stat(CHROMIUM_EXECUTABLE_PATH)
            os.chmod(CHROMIUM_EXECUTABLE_PATH, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
            
        # 2. Ensure 'chrome_crashpad_handler' is executable (usually in the same directory)
        chromium_dir = os.path.dirname(CHROMIUM_EXECUTABLE_PATH)
        crashpad_path = os.path.join(chromium_dir, "chrome_crashpad_handler")
        if os.path.exists(crashpad_path):
            if not os.access(crashpad_path, os.X_OK):
                print(f"[DEBUG] Setting executable permission for Crashpad handler: {crashpad_path}")
                st_cp = os.stat(crashpad_path)
                os.chmod(crashpad_path, st_cp.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    except Exception as e:
        print(f"[WARNING] Failed to set permissions for Chromium: {e}")


class ChartRenderer:
    """Manages Playwright browser instance for reusing across multiple chart renderings."""
    def __init__(self):
        _ensure_chromium_permissions()
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=True,
            executable_path=CHROMIUM_EXECUTABLE_PATH,
            args=[
                '--disable-crash-reporter',      # <--- 新增这一行：禁用崩溃报告组件
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-dev-shm-usage',
                '--disable-accelerated-2d-canvas',
                '--no-first-run',
                '--no-zygote',
                '--disable-gpu',
                '--disable-web-security',
                '--disable-features=VizDisplayCompositor,CrashReporter',
                '--run-all-compositor-stages-before-draw',
                '--disable-background-timer-throttling',
                '--disable-backgrounding-occluded-windows',
                '--disable-renderer-backgrounding',
                '--disable-breakpad'
            ]
        )
        self.context = self.browser.new_context()
        print(f"[DEBUG] ChartRenderer initialized with browser")

    def render(self, chart_html: str, width: int = 800, height: int = 600) -> Optional[bytes]:
        page = None
        try:
            print(f"[DEBUG] Starting rendering with ChartRenderer, HTML length: {len(chart_html)}")
            page = self.context.new_page()
            
            # Set viewport
            page.set_viewport_size({"width": width, "height": height})
            
            # Set timeout
            page.set_default_timeout(60000)
            
            # Load HTML content
            page.set_content(chart_html, wait_until="domcontentloaded", timeout=60000)
            
            # Wait for ECharts
            try:
                page.wait_for_function("() => window.echarts !== undefined", timeout=10000)
            except Exception:
                pass # Continue anyway
            
            # Wait for chart
            try:
                page.wait_for_selector('canvas, svg', timeout=15000)
            except Exception:
                pass
                
            # Extra wait - reduced from 3000ms to 1000ms as reused browser is faster
            page.wait_for_timeout(1000)
            
            # Check elements
            chart_elements = page.query_selector_all('canvas, svg')
            if len(chart_elements) == 0:
                print(f"[DEBUG] No chart elements found, waiting longer...")
                page.wait_for_timeout(3000)
                chart_elements = page.query_selector_all('canvas, svg')
            
            if len(chart_elements) > 0:
                print(f"[DEBUG] Found {len(chart_elements)} chart elements")
            
            screenshot_bytes = page.screenshot(type="png", full_page=True)
            print(f"[DEBUG] Screenshot taken, size: {len(screenshot_bytes)} bytes")
            
            return screenshot_bytes
            
        except Exception as e:
            print(f"[ERROR] Error rendering with ChartRenderer: {e}")
            import traceback
            traceback.print_exc()
            return None
        finally:
            if page:
                try:
                    page.close()
                except:
                    pass

    def close(self):
        if self.browser:
            self.browser.close()
            self.browser = None
        if self.playwright:
            self.playwright.stop()
            self.playwright = None
        print(f"[DEBUG] ChartRenderer closed")

    def __del__(self):
        self.close()


def _get_temp_dir() -> str:
    """获取跨平台的临时目录路径"""
    return tempfile.gettempdir()   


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
    
    # 然后检查临时目录下的文件
    tmp_echarts = os.path.join(_get_temp_dir(), "echarts.min.js")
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


def _draw_header_footer(canvas_obj, doc, title_text: str = "领导力测评报告"):
    """绘制统一页眉与页脚（页码）。"""
    canvas_obj.saveState()
    # 页眉：左上角 Logo + 右侧固定标题
    text_y = A4[1] - 1.5 * cm
    text_x = 2 * cm

    try:
        # 如果 Logo 文件存在，则先绘制 Logo，再在其右侧绘制标题文字
        if os.path.exists(LOGO_PATH):
            logo_height = 0.9 * cm
            logo_width = 2.5 * cm
            canvas_obj.drawImage(
                LOGO_PATH,
                text_x,
                text_y - 0.2 * cm,  # 略微下移，使 Logo 与文字对齐
                width=logo_width,
                height=logo_height,
                preserveAspectRatio=True,
                mask="auto",
            )
            text_x = text_x + logo_width + 0.3 * cm
    except Exception:
        # Logo 绘制失败时，忽略错误，仅保留文字页眉
        pass

    # 右侧固定标题文字（不再使用传入的 title_text）
    header_text = "央企领导力测评报告"
    canvas_obj.setFont(DEFAULT_CJK_FONT, 9)
    canvas_obj.setFillColor(colors.HexColor("#7f8c8d"))
    canvas_obj.drawRightString(A4[0] - 2 * cm, text_y, header_text)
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


def _render_chart_to_png_playwright(chart_html: str, width: int = 800, height: int = 600, renderer: Optional['ChartRenderer'] = None) -> Optional[bytes]:
    """使用playwright将图表HTML渲染为PNG"""
    if renderer:
        return renderer.render(chart_html, width, height)

    try:
        print(f"[DEBUG] Starting playwright rendering, HTML length: {len(chart_html)}")
        _ensure_chromium_permissions()
        
        with sync_playwright() as p:
            # 启动浏览器 - 添加更多配置选项
            browser = p.chromium.launch(
                headless=True,                
                executable_path=CHROMIUM_EXECUTABLE_PATH,
                args=[
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-accelerated-2d-canvas',
                    '--no-first-run',
                    '--no-zygote',
                    '--disable-gpu',
                    '--disable-web-security',
                    '--disable-features=VizDisplayCompositor,CrashReporter',
                    '--run-all-compositor-stages-before-draw',
                    '--disable-background-timer-throttling',
                    '--disable-backgrounding-occluded-windows',
                    '--disable-renderer-backgrounding',
                    '--disable-breakpad'
                ]
            )
            page = browser.new_page()
            
            # 设置页面大小
            page.set_viewport_size({"width": width, "height": height})
            print(f"[DEBUG] Viewport set to {width}x{height}")
            
            # 设置更长的超时时间（60秒）
            page.set_default_timeout(60000)
            
            # 加载HTML内容，使用domcontentloaded而不是load，更快
            page.set_content(chart_html, wait_until="domcontentloaded", timeout=60000)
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
            debug_html_path = os.path.join(_get_temp_dir(), f"debug_chart_{uuid.uuid4().hex[:8]}.html")
            with open(debug_html_path, 'w', encoding='utf-8') as f:
                f.write(chart_html)
            print(f"[DEBUG] Debug HTML saved to: {debug_html_path}")
            
            # 保存调试用的PNG文件
            debug_png_path = os.path.join(_get_temp_dir(), f"debug_chart_{uuid.uuid4().hex[:8]}.png")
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


def _render_chart_to_png(chart_html: str, width: int = 800, height: int = 600, renderer: Optional['ChartRenderer'] = None) -> Optional[bytes]:
    """使用playwright将图表HTML渲染为PNG，带备用方案"""
    # 首先尝试playwright
    result = _render_chart_to_png_playwright(chart_html, width, height, renderer)
    
    if result and len(result) > 1000:  # 如果PNG大小合理
        print(f"[DEBUG] Playwright rendering successful")
        return result
    else:
        print(f"[DEBUG] Playwright rendering failed or produced small image, trying alternative method...")
        
        # 备用方案：创建占位符图片
        try:
            # 保存HTML文件用于调试
            debug_html_path = os.path.join(_get_temp_dir(), f"fallback_chart_{uuid.uuid4().hex[:8]}.html")
            with open(debug_html_path, 'w', encoding='utf-8') as f:
                f.write(chart_html)
            print(f"[DEBUG] Fallback HTML saved to: {debug_html_path}")
            
            # 尝试使用 Pillow 创建占位符图片（跨平台兼容）
            try:
                from PIL import Image, ImageDraw, ImageFont
                
                # 创建白色背景图片
                img = Image.new('RGB', (width, height), color='white')
                draw = ImageDraw.Draw(img)
                
                # 绘制边框
                draw.rectangle([0, 0, width-1, height-1], outline='black', width=2)
                
                # 绘制文本
                try:
                    # 尝试使用系统字体
                    font = ImageFont.truetype("arial.ttf", 24)
                except:
                    try:
                        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 24)
                    except:
                        font = ImageFont.load_default()
                
                text = "图表加载中...\nChart Loading..."
                # 计算文本位置（居中）
                bbox = draw.textbbox((0, 0), text, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                text_x = (width - text_width) // 2
                text_y = (height - text_height) // 2
                
                draw.text((text_x, text_y), text, fill='black', font=font)
                
                # 转换为字节
                img_bytes = io.BytesIO()
                img.save(img_bytes, format='PNG')
                png_data = img_bytes.getvalue()
                print(f"[DEBUG] Fallback placeholder created with Pillow, size: {len(png_data)} bytes")
                return png_data
                
            except ImportError:
                # 如果 Pillow 不可用，尝试使用 reportlab renderPM
                try:
                    from reportlab.graphics.shapes import Drawing, Rect, String
                    from reportlab.graphics import renderPM
                    
                    drawing = Drawing(width, height)
                    drawing.add(Rect(0, 0, width, height, fillColor='white', strokeColor='black'))
                    drawing.add(String(width//2, height//2, "Chart Loading...", textAnchor="middle"))
                    
                    png_data = renderPM.drawToString(drawing, fmt='PNG')
                    print(f"[DEBUG] Fallback placeholder created with renderPM, size: {len(png_data)} bytes")
                    return png_data
                except Exception as e2:
                    print(f"[ERROR] Both Pillow and renderPM failed: {e2}")
                    # 最后备用：返回一个最小的有效 PNG
                    # 1x1 像素的透明 PNG
                    minimal_png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
                    print(f"[DEBUG] Using minimal placeholder PNG")
                    return minimal_png
            
        except Exception as e:
            print(f"[ERROR] Fallback rendering failed: {e}")
            # 返回最小的有效 PNG
            minimal_png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
            return minimal_png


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

    # changed
    # table = Table(normalized, colWidths=[4.5 * cm, 5.5 * cm, 5.5 * cm], hAlign="CENTER")
    # 表格总宽度调整为19cm
    table = Table(normalized, colWidths=[5.4 * cm, 6.8 * cm, 6.8 * cm], hAlign="CENTER")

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


def _create_radar_chart_pyecharts(option: Dict[str, Any], renderer: Optional['ChartRenderer'] = None) -> Optional[bytes]:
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
        debug_html_path = os.path.join(_get_temp_dir(), f"radar_chart_{uuid.uuid4().hex[:8]}.html")
        with open(debug_html_path, 'w', encoding='utf-8') as f:
            f.write(complete_html)
        print(f"[DEBUG] Radar chart HTML saved to: {debug_html_path}")
        
        # 转换为PNG
        png_bytes = _render_chart_to_png(complete_html, 800, 600, renderer)
        
        if png_bytes:
            print(f"[DEBUG] PyECharts radar chart PNG created successfully")
            return png_bytes
        else:
            print(f"[DEBUG] Failed to render radar chart to PNG")
        return None

    except Exception as e:
        print(f"[DEBUG] PyECharts radar chart generation failed: {e}")
        return None


def _create_rose_chart_pyecharts(abilities_data: Dict[str, float], color_list: Optional[List[str]] = None, renderer: Optional['ChartRenderer'] = None) -> Optional[bytes]:
    """使用pyecharts创建玫瑰图并转换为PNG
    
    Args:
        abilities_data: 能力维度数据字典，格式为 {'维度名称': 数值}
        color_list: 可选的颜色列表，如果不提供则使用默认颜色
    
    Returns:
        PNG字节数据，如果失败则返回None
    """
    try:
        print(f"[DEBUG] Starting pyecharts rose chart generation...")
        
        # 默认颜色列表
        default_color_list = [
            '#349CA9',  # 高效沟通与执行落地
            '#C12E34',  # 人格特质与自我发展
            '#E7B600',  # 情境适配与战略决策
            '#0098D9',  # 团队赋能与跨域协同
            '#2B811C',  # 创新变革与价值创造
            '#015EAB'   # 战略大局与政治素养
        ]
        
        # 使用提供的颜色列表或默认颜色列表
        if color_list is None:
            color_list = default_color_list
        
        # 确保颜色列表长度足够
        if len(color_list) < len(abilities_data):
            # 如果颜色不够，循环使用
            color_list = (color_list * ((len(abilities_data) // len(color_list)) + 1))[:len(abilities_data)]
        
        print(f"[DEBUG] Creating rose chart with {len(abilities_data)} dimensions")
        
        # 构建pyecharts玫瑰图
        pie = Pie(init_opts=opts.InitOpts(
            width='1000px', 
            height='600px', 
            bg_color='white',
            theme=ThemeType.WHITE
        ))
        
        # 设置颜色列表（必须在 add 之前调用）
        pie.set_colors(color_list)
        
        # 组装数据（保持顺序和颜色列表一致）
        data = [[name, value] for name, value in abilities_data.items()]
        
        pie.add(
            '',
            data,
            radius=['10%', '70%'],  # 空心效果
            center=['50%', '50%'],
            rosetype="radius"
        ).set_series_opts(
            # 标签样式：加粗 + 文字颜色匹配花瓣颜色 + 格式为"名称(数值)"
            label_opts=opts.LabelOpts(
                formatter="{b}({c})",
                font_weight='bold',  # 文字加粗核心配置
                font_size=18,        # 可选：调整文字大小更清晰
                color='inherit'      # 文字颜色继承花瓣颜色（关键：和花瓣同色）
            ),
            itemstyle_opts=opts.ItemStyleOpts(
                border_color='white', 
                border_width=1       # 花瓣间白色分隔线，匹配原图风格
            )
        ).set_global_opts(
            title_opts=opts.TitleOpts(
                title='',
                pos_left='center',
                pos_top='20',
                title_textstyle_opts=opts.TextStyleOpts(
                    color='black', 
                    font_size=16,
                    font_weight='bold'  # 标题也加粗（可选，提升美观度）
                )
            ),
            legend_opts=opts.LegendOpts(is_show=False)
        )
        
        # 渲染为HTML片段
        chart_html = pie.render_embed()
        print(f"[DEBUG] Rose chart HTML generated, length: {len(chart_html)}")
        
        # 创建完整的HTML页面（包含本地ECharts库）
        complete_html = _create_complete_html(chart_html)
        print(f"[DEBUG] Complete HTML generated, length: {len(complete_html)}")
        
        # 保存HTML到文件用于调试
        debug_html_path = os.path.join(_get_temp_dir(), f"rose_chart_{uuid.uuid4().hex[:8]}.html")
        with open(debug_html_path, 'w', encoding='utf-8') as f:
            f.write(complete_html)
        print(f"[DEBUG] Rose chart HTML saved to: {debug_html_path}")
        
        # 转换为PNG
        png_bytes = _render_chart_to_png(complete_html, 800, 600, renderer)
        
        if png_bytes:
            print(f"[DEBUG] PyECharts rose chart PNG created successfully")
            return png_bytes
        else:
            print(f"[DEBUG] Failed to render rose chart to PNG")
        return None
        
    except Exception as e:
        print(f"[DEBUG] PyECharts rose chart generation failed: {e}")
        import traceback
        traceback.print_exc()
        return None


def _create_chord_chart_pyecharts(option: Dict[str, Any], renderer: Optional['ChartRenderer'] = None) -> Optional[bytes]:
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
        debug_html_path = os.path.join(_get_temp_dir(), f"chord_chart_{uuid.uuid4().hex[:8]}.html")
        with open(debug_html_path, 'w', encoding='utf-8') as f:
            f.write(complete_html)
        print(f"[DEBUG] Chord chart HTML saved to: {debug_html_path}")
        
        # 转换为PNG
        png_bytes = _render_chart_to_png(complete_html, 800, 600, renderer)
        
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


# 生成代码主要函数
def render_pdf(base_dir: str, title: str, subtitle: Optional[str], name: Optional[str], review_text, analysis_text: Optional[str], scores: List[ScoreItem], grades, \
    image_url: Optional[str], radar_option: Optional[Dict[str, Any]] = None, chord_option: Optional[Dict[str, Any]] = None, evaluation_chord_option: Optional[Dict[str, Any]] = None, \
    rose_chart_data: Optional[Dict[str, float]] = None, rose_chart_colors: Optional[List[str]] = None, second_level_scores: Optional[Dict[str, float]] = None, book_recommendation_text: Optional[str] = None) \
        -> str:
    """使用pyecharts和playwright渲染PDF"""
    # 初始化共享的图表渲染器
    renderer = ChartRenderer()
    
    styles = _build_styles()
    output_dir = ensure_output_dir(base_dir)

    report_id = uuid.uuid4().hex[:12]
    filename = f"report_leadership_{report_id}.pdf"
    output_path = os.path.join(output_dir, filename)

    try:
        import json
        results_dir = os.path.join(os.path.dirname(__file__), "results")
        os.makedirs(results_dir, exist_ok=True)
        json_path = os.path.join(results_dir, "leadership_metric_scores.json")
        scores_data = {}
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    scores_data = json.load(f)
            except Exception:
                pass
        
        second_level_scores_list = []
        if second_level_scores:
            second_level_scores_list = [item["score"] for item in second_level_scores.values()]
        
        scores_data[report_id] = {
            "grades": grades,
            "first_level_scores": rose_chart_data,
            "second_level_scores": second_level_scores,
            "second_level_scores_list": second_level_scores_list
        }
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(scores_data, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Error saving metric scores: {e}")

    story = []

    # 标题部分（已改为仅在页眉中显示固定标题，取消居中大标题）
    # 如果需要副标题说明，可继续在正文顶部展示
    if subtitle:
        # 说明部分
        story.append(Paragraph(subtitle, styles["SubTitle"]))
        # story.append(Paragraph("说明", styles["SectionHeader"]))
        story.append(Paragraph("本报告基于自动化服务生成。已完成自动化PDF生成开发，兼容文本和图表样式的内容和图表的渲染。", styles["BodySmall"]))

    report_date = datetime.datetime.now().strftime("%Y-%m-%d")
    story.append(Paragraph(f"报告日期：{report_date}", styles["BodySmall"]))        
        


    story.append(Paragraph("领导力测评简介", styles["SectionHeader"]))
        # 处理测评人信息，支持换行
    if name:
        # story.append(Spacer(1, 0.5 * cm))
        para_list = name.split("\n")
        # 根据解析到的因子等级映射进行关键字高亮
        for para in para_list:
            story.append(Paragraph(para, styles["Body"]))

    # 玫瑰图部分 - 四列表格：维度、分数、结果、玫瑰图
    if rose_chart_data:
        rose_png = _create_rose_chart_pyecharts(rose_chart_data, rose_chart_colors, renderer=renderer)
        if rose_png:
            try:
                from PIL import Image as PILImage
                from reportlab.platypus import Image as RLImage
                
                # 判断高分/中分/低分
                def get_score_level(score):
                    return "低分" if score < 100 else "中分" if score < 140 else "高分"
                
                # 裁剪白边
                def trim_white_borders(img):
                    """裁剪图片的白色边框"""
                    from PIL import ImageChops
                    # 转换为RGB模式
                    if img.mode != 'RGB':
                        rgb_img = PILImage.new('RGB', img.size, (255, 255, 255))
                        if img.mode == 'RGBA':
                            rgb_img.paste(img, mask=img.split()[3])
                        else:
                            rgb_img.paste(img)
                        img = rgb_img
                    bg = PILImage.new('RGB', img.size, (255, 255, 255))
                    diff = ImageChops.difference(img, bg)
                    diff = ImageChops.add(diff, diff, 2.0, -100)
                    bbox = diff.getbbox()
                    if bbox:
                        return img.crop(bbox)
                    return img
                
                # 处理玫瑰图：裁剪白边并放大
                pil_img = PILImage.open(io.BytesIO(rose_png))
                pil_img = trim_white_borders(pil_img)
                output_buffer = io.BytesIO()
                pil_img.save(output_buffer, format='PNG')
                output_buffer.seek(0)
                rose_img = RLImage(output_buffer)
                rose_img._restrictSize(8 * cm, 10 * cm)  # 放大玫瑰图
                
                # 创建四列表格数据
                table_data = [["维度", "分数", "结果", "能力维度评分玫瑰图"]]
                for dimension, score in rose_chart_data.items():
                    level = get_score_level(score)
                    # 第一行添加玫瑰图，其他行为空
                    if len(table_data) == 1:
                        table_data.append([dimension, str(score), level, rose_img])
                    else:
                        table_data.append([dimension, str(score), level, ""])
                
                # 创建表格

                 # changed
                # 表格总宽度调整为19cm
                table = Table(table_data, colWidths=[4.3 * cm, 2.2 * cm, 2.7 * cm, 9.8 * cm], hAlign="CENTER")
                # table = Table(table_data, colWidths=[1.0 * cm, 2.0 * cm, 2.0 * cm, 13 * cm], hAlign="CENTER")
                table_style = [
                    ("FONTNAME", (0, 0), (-1, -1), DEFAULT_CJK_FONT),
                    ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#2b4c7e")),
                    ("ALIGN", (0, 0), (0, -1), "LEFT"),
                    ("ALIGN", (1, 0), (2, -1), "CENTER"),
                    ("ALIGN", (3, 0), (3, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dfe6ee")),
                ]
                
                # 为结果列添加颜色
                for i in range(1, len(table_data)):
                    level_text = table_data[i][2] if len(table_data[i]) >= 3 else ""
                    color_map = {"高分": "#2E8B57", "中分": "#DAA520", "低分": "#DC143C"}
                    if level_text in color_map:
                        table_style.append(("TEXTCOLOR", (2, i), (2, i), colors.HexColor(color_map[level_text])))
                
                # 合并第四列单元格（玫瑰图跨所有行）
                table_style.append(("SPAN", (3, 1), (3, -1)))
                
                table_style.extend(_zebra_table_style(len(table_data)))
                table.setStyle(TableStyle(table_style))
                
                story.append(KeepTogether([table, Spacer(1, 0.5 * cm)]))
            except Exception as e:
                print(f"[DEBUG] Error adding rose chart to PDF: {e}")
                import traceback
                traceback.print_exc()

    
    # # 综合分析
    # story.append(Paragraph("综合分析", styles["SectionHeader"]))

    # # 分数表格
    # if scores:
    #     table_data = [["项目", "分数"]]
    #     for item in scores:
    #         table_data.append([item.label, f"{item.score:.2f}"])
    #     table = Table(table_data, colWidths=[10 * cm, 4 * cm], hAlign="CENTER")
    #     base_style = [
    #         ("FONTNAME", (0, 0), (-1, -1), DEFAULT_CJK_FONT),
    #         ("FONTSIZE", (0, 0), (-1, -1), 9.5),
    #         ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")),
    #         ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#2b4c7e")),
    #         ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    #         ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    #         ("TOPPADDING", (0, 0), (-1, -1), 5),
    #         ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    #         ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dfe6ee")),
    #     ]
    #     table.setStyle(TableStyle(base_style + _zebra_table_style(len(table_data))))
    #     story.append(KeepTogether([table, Spacer(1, 0.5 * cm)]))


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



    # 维度雷达图表格 - 四行六列
    if radar_option:
        try:
            from PIL import Image as PILImage
            from reportlab.platypus import Image as RLImage
            from PIL import ImageChops
            
            # 维度到因子的映射（根据图片描述）
            dimension_factors = {
                '人格特质与自我发展': ['情绪稳定性', '人际敏感性', '抗压与韧性', '自我反省力', '学习主动性', '人际开放性'],
                '情境适配与战略决策': ['情景灵活性', '新兴业务适配', '战略落地追踪', '风险预判把控', '整合与决策', '战略洞察拆解'],
                '团队赋能与跨域协同': ['人才识别与培养', '后备梯队建设', '横向协同与对接', '向上沟通与资源争取', '冲突化解力', '团队激励与凝聚'],
                '创新变革与价值创造': ['创新氛围营造', '容错担当', '成本-效益平衡', '创新项目管理', '商业机会识别', '变革愿景传递'],
                '战略大局与政治素养': ['政治判断力', '责任与担当', '企业使命传递', '政策学习与传导', '国家战略响应', '大局意识'],
                '高效沟通与执行落地': ['向下沟通与反馈倾听', '执行效果复盘', '执行问题解决', '执行进度跟踪', '执行计划制定', '跨部门沟通协调']
            }
            
            # 裁剪白边函数
            def trim_white_borders(img):
                if img.mode != 'RGB':
                    rgb_img = PILImage.new('RGB', img.size, (255, 255, 255))
                    if img.mode == 'RGBA':
                        rgb_img.paste(img, mask=img.split()[3])
                    else:
                        rgb_img.paste(img)
                    img = rgb_img
                bg = PILImage.new('RGB', img.size, (255, 255, 255))
                diff = ImageChops.difference(img, bg)
                diff = ImageChops.add(diff, diff, 2.0, -100)
                bbox = diff.getbbox()
                if bbox:
                    return img.crop(bbox)
                return img
            
            # 为单个维度生成简化雷达图（无标题、无图例）
            def create_simple_radar(factors, values):
                """为单个维度生成简化的雷达图"""
                indicators = [opts.RadarIndicatorItem(name=factor, max_=30) for factor in factors]
                radar = (
                    Radar(init_opts=opts.InitOpts(
                        width="600px",
                        height="400px",
                        bg_color='white',
                        theme=ThemeType.WHITE
                    ))
                    .add_schema(
                        schema=indicators,
                        splitarea_opt=opts.SplitAreaOpts(
                            is_show=True, 
                            areastyle_opts=opts.AreaStyleOpts(opacity=0.1)
                        ),
                        textstyle_opts=opts.TextStyleOpts(color="#333", font_size=20),
                    )
                    .add(
                        series_name="",
                        data=[values],
                        areastyle_opts=opts.AreaStyleOpts(opacity=0.3, color="#73c0de"),  # 浅蓝色填充
                        linestyle_opts=opts.LineStyleOpts(color="#4169E1", width=2),  # 深蓝色线条
                        label_opts=opts.LabelOpts(is_show=False)
                    )
                    .set_global_opts(
                        title_opts=opts.TitleOpts(is_show=False),
                        legend_opts=opts.LegendOpts(is_show=False),
                        toolbox_opts=opts.ToolboxOpts(is_show=False),
                        tooltip_opts=opts.TooltipOpts(is_show=False)
                    )
                )
                chart_html = radar.render_embed()
                complete_html = _create_complete_html(chart_html)
                png_bytes = _render_chart_to_png(complete_html, 600, 400, renderer)
                if png_bytes:
                    pil_img = PILImage.open(io.BytesIO(png_bytes))
                    pil_img = trim_white_borders(pil_img)
                    output_buffer = io.BytesIO()
                    pil_img.save(output_buffer, format='PNG')
                    output_buffer.seek(0)
                    img = RLImage(output_buffer)
                    img._restrictSize(4 * cm, 4 * cm)
                    return img
                return None
            
            # 获取维度顺序
            dimensions_order = ['人格特质与自我发展', '情境适配与战略决策', '团队赋能与跨域协同', 
                              '创新变革与价值创造', '战略大局与政治素养', '高效沟通与执行落地']
            
            # 因子代码映射（用于从second_level_scores获取真实分数）
            factor_code_map = {
                '人格特质与自我发展': ['A1', 'A6', 'A5', 'A4', 'A3', 'A2'],
                '情境适配与战略决策': ['B1', 'B6', 'B5', 'B4', 'B3', 'B2'],
                '团队赋能与跨域协同': ['C1', 'C6', 'C5', 'C4', 'C3', 'C2'],
                '创新变革与价值创造': ['D1', 'D6', 'D5', 'D4', 'D3', 'D2'],
                '战略大局与政治素养': ['E1', 'E6', 'E5', 'E4', 'E3', 'E2'],
                '高效沟通与执行落地': ['F1', 'F6', 'F5', 'F4', 'F3', 'F2']
            }
            
            # 为每个维度生成雷达图（使用真实数据）
            radar_images = {}
            for dim in dimensions_order:
                factors = dimension_factors.get(dim, [])
                factor_codes = factor_code_map.get(dim, [])
                
                # 从second_level_scores获取真实分数
                if second_level_scores and len(factor_codes) == len(factors):
                    values = []
                    for factor_code in factor_codes:
                        factor_data = second_level_scores.get(factor_code, {})
                        score = factor_data.get('score', 0) if isinstance(factor_data, dict) else 0
                        values.append(score)
                else:
                    # 如果没有second_level_scores数据，使用默认值
                    values = [0] * len(factors) if len(factors) == 6 else [120] * 6
                
                radar_img = create_simple_radar(factors, values)
                if radar_img:
                    radar_images[dim] = radar_img
            
            # 创建四行六列表格
            table_data = []
            # 第一行：三个标题单元格（每个占两列）
            row1 = [
                Paragraph("人格特质与自我发展", ParagraphStyle(
                    name="DimTitle",
                    parent=styles["Body"],
                    fontSize=10,
                    textColor=colors.white,
                    alignment=1  # CENTER
                )),
                "",
                Paragraph("情境适配与战略决策", ParagraphStyle(
                    name="DimTitle2",
                    parent=styles["Body"],
                    fontSize=10,
                    textColor=colors.white,
                    alignment=1
                )),
                "",
                Paragraph("团队赋能与跨域协同", ParagraphStyle(
                    name="DimTitle3",
                    parent=styles["Body"],
                    fontSize=10,
                    textColor=colors.white,
                    alignment=1
                )),
                ""
            ]
            table_data.append(row1)
            
            # 第二行：六个雷达图
            row2 = [
                radar_images.get('人格特质与自我发展', ""),
                "",
                radar_images.get('情境适配与战略决策', ""),
                "",
                radar_images.get('团队赋能与跨域协同', ""),
                ""
            ]
            table_data.append(row2)
            
            # 第三行：三个标题单元格（每个占两列）
            row3 = [
                Paragraph("创新变革与价值创造", ParagraphStyle(
                    name="DimTitle4",
                    parent=styles["Body"],
                    fontSize=10,
                    textColor=colors.white,
                    alignment=1
                )),
                "",
                Paragraph("战略大局与政治素养", ParagraphStyle(
                    name="DimTitle5",
                    parent=styles["Body"],
                    fontSize=10,
                    textColor=colors.white,
                    alignment=1
                )),
                "",
                Paragraph("高效沟通与执行落地", ParagraphStyle(
                    name="DimTitle6",
                    parent=styles["Body"],
                    fontSize=10,
                    textColor=colors.white,
                    alignment=1
                )),
                ""
            ]
            table_data.append(row3)
            
            # 第四行：六个雷达图
            row4 = [
                radar_images.get('创新变革与价值创造', ""),
                "",
                radar_images.get('战略大局与政治素养', ""),
                "",
                radar_images.get('高效沟通与执行落地', ""),
                ""
            ]
            table_data.append(row4)
            
            # changed
            # 创建表格（A4宽度约21cm，减去边距2cm，可用19cm，六列平均约3.17cm）
            # 表格总宽度调整为19cm
            table = Table(table_data, colWidths=[3.17 * cm] * 6, hAlign="CENTER")

            table_style = [
                ("FONTNAME", (0, 0), (-1, -1), DEFAULT_CJK_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dfe6ee")),
            ]
            
            # 设置第一行和第三行的背景色和文字颜色，并合并单元格
            table_style.extend([
                ("BACKGROUND", (0, 0), (1, 0), colors.HexColor("#C12E34")),
                ("SPAN", (0, 0), (1, 0)),
                ("BACKGROUND", (2, 0), (3, 0), colors.HexColor("#E7B600")),
                ("SPAN", (2, 0), (3, 0)),
                ("BACKGROUND", (4, 0), (5, 0), colors.HexColor("#0098D9")),
                ("SPAN", (4, 0), (5, 0)),
                ("BACKGROUND", (0, 2), (1, 2), colors.HexColor("#2B811C")),
                ("SPAN", (0, 2), (1, 2)),
                ("BACKGROUND", (2, 2), (3, 2), colors.HexColor("#015EAB")),
                ("SPAN", (2, 2), (3, 2)),
                ("BACKGROUND", (4, 2), (5, 2), colors.HexColor("#349CA9")),
                ("SPAN", (4, 2), (5, 2)),
            ])
            
            # 合并第二行和第四行的雷达图单元格
            for col in range(0, 6, 2):
                table_style.append(("SPAN", (col, 1), (col+1, 1)))
                table_style.append(("SPAN", (col, 3), (col+1, 3)))
            
            # changed
            # 设置第二行和第四行的高度为6.5cm
            table_style.append(("ROWHEIGHTS", (0, 1), (-1, 1), 6.5 * cm))  # 第二行（雷达图行）
            table_style.append(("ROWHEIGHTS", (0, 3), (-1, 3), 6.5 * cm))  # 第四行（雷达图行）
            
            table.setStyle(TableStyle(table_style))
            story.append(KeepTogether([table, Spacer(1, 0.5 * cm)]))
        except Exception as e:
            print(f"[DEBUG] Error creating dimension radar table: {e}")
            import traceback
            traceback.print_exc()


    if review_text:
        para_list = review_text.split("\n")
        # 根据解析到的因子等级映射进行关键字高亮
        for para in para_list:
            story.append(Paragraph(para, styles["Body"]))

    
    # 维度顺序和因子代码映射
    dimensions_order = ['人格特质与自我发展', '情境适配与战略决策', '团队赋能与跨域协同', 
                      '创新变革与价值创造', '战略大局与政治素养', '高效沟通与执行落地']
    dimension_desc_map = {
        '人格特质与自我发展': '该维度展现管理者内在稳定的心理倾向与行为发展范式，是管理者履职过程中核心能力发挥的基础性心理保障与能力发展内核。',
        '情境适配与战略决策': '该维度展现管理者基于环境动态感知的战略响应与决策范式，是管理者在易变、复杂、不确定、模糊的环境下维系组织战略韧性与发展动能的核心能力体系。',
        '团队赋能与跨域协同': '该维度展现管理者基于团队发展需求与组织协同目标的能力体系，是管理者在组织分工细化背景下推动团队效能最大化与组织整体协同的核心能力集群。',
        '创新变革与价值创造': '该维度展现管理者驱动组织突破既有范式、实现价值增量的能力体系，是管理者在市场竞争加剧背景下，维系组织核心竞争力与可持续发展的关键能力集群。',
        '战略大局与政治素养': '该维度展现管理者立足宏观格局把握发展方向、践行政治要求的综合能力体系，融合战略管理理论、组织政治理论与使命管理理论，是管理者在复杂宏观环境下，保障组织发展方向正确、履行社会责任的核心能力支撑。',
        '高效沟通与执行落地': '该维度展现管理者通过顺畅信息传递推动目标精准落地的综合能力体系，是管理者在任务复杂度提升背景下，保障组织指令通畅、目标高效落地的核心能力支撑。'
    }

    dimension_factors_map = {
        '人格特质与自我发展': ['情绪稳定性', '人际敏感性', '抗压与韧性', '自我反省力', '学习主动性', '人际开放性'],
        '情境适配与战略决策': ['情景灵活性', '新兴业务适配', '战略落地追踪', '风险预判把控', '整合与决策', '战略洞察拆解'],
        '团队赋能与跨域协同': ['人才识别与培养', '后备梯队建设', '横向协同与对接', '向上沟通与资源争取', '冲突化解力', '团队激励与凝聚'],
        '创新变革与价值创造': ['创新氛围营造', '容错担当', '成本-效益平衡', '创新项目管理', '商业机会识别', '变革愿景传递'],
        '战略大局与政治素养': ['政治判断力', '责任与担当', '企业使命传递', '政策学习与传导', '国家战略响应', '大局意识'],
        '高效沟通与执行落地': ['向下沟通与反馈倾听', '执行效果复盘', '执行问题解决', '执行进度跟踪', '执行计划制定', '跨部门沟通协调']
    }
    factor_code_map = {
        '人格特质与自我发展': ['A1', 'A6', 'A5', 'A4', 'A3', 'A2'],
        '情境适配与战略决策': ['B1', 'B6', 'B5', 'B4', 'B3', 'B2'],
        '团队赋能与跨域协同': ['C1', 'C6', 'C5', 'C4', 'C3', 'C2'],
        '创新变革与价值创造': ['D1', 'D6', 'D5', 'D4', 'D3', 'D2'],
        '战略大局与政治素养': ['E1', 'E6', 'E5', 'E4', 'E3', 'E2'],
        '高效沟通与执行落地': ['F1', 'F6', 'F5', 'F4', 'F3', 'F2']
    }
    
    # 颜色映射
    color_map = {
        '高分': colors.HexColor('#91ABDF'),
        '中分': colors.HexColor('#ACD78D'),
        '低分': colors.HexColor('#F4B382')
    }
    
    # 遍历六个一级维度
    for dim_name in dimensions_order:
        # 1. 一级维度标题
        story.append(Paragraph(dim_name, styles["SectionHeader"]))
        story.append(Paragraph(dimension_desc_map[dim_name], styles["Body"]))
        story.append(Spacer(1, 0.3 * cm))
        
        # 2. 表现评价表格（复用已有代码）
        # 添加"结果分析"标题
        story.append(Paragraph("结果分析", styles["SectionHeader"]))
        story.append(Spacer(1, 0.2 * cm))
        
        chinese_style = ParagraphStyle(
            'ChineseStyle',
            parent=styles['Body'],
            fontName=DEFAULT_CJK_FONT,
            fontSize=12,
            textColor=colors.white,
            alignment=1,
            leading=14,
        )
        table_data = [[
            Paragraph('表现优秀', chinese_style),
            Paragraph('表现待提升', chinese_style),
            Paragraph('状态表现弱', chinese_style)
        ]]
        # changed
        # 表格总宽度调整为19cm（3列平均分配）
        table = Table(table_data, colWidths=[6.33 * cm, 6.33 * cm, 6.34 * cm], hAlign="LEFT")
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, 0), colors.HexColor('#91ABDF')),
            ('BACKGROUND', (1, 0), (1, 0), colors.HexColor('#ACD78D')),
            ('BACKGROUND', (2, 0), (2, 0), colors.HexColor('#F4B382')),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ]))
        story.append(table)
        
        # 添加说明文字（斜体、小字号）
        note_style = ParagraphStyle(
            'NoteStyle',
            parent=styles['BodySmall'],
            fontName=DEFAULT_CJK_FONT,
            fontSize=8,
            alignment=0,  # 左对齐
            spaceAfter=6,
        )
        story.append(Paragraph("<i>*0-2为状态表现弱，3-4为状态待提升，5-6为表现优秀</i>", note_style))
        story.append(Spacer(1, 0.2 * cm))  # 减少间距，避免强制换页
        
        # 3. 一列12行表格（6个二级维度，每个占2行）
        factors = dimension_factors_map.get(dim_name, [])
        factor_codes = factor_code_map.get(dim_name, [])
        detail_table_data = []
        
        for factor_name, factor_code in zip(factors, factor_codes):
            # 获取因子数据
            factor_data = second_level_scores.get(factor_code, {})
            level = factor_data.get('level', '低分')
            bg_color = color_map.get(level, color_map['低分'])
            
            # 奇数行：二级维度名称
            detail_table_data.append([Paragraph(factor_name, ParagraphStyle(
                'FactorName',
                parent=styles['Body'],
                fontName=DEFAULT_CJK_FONT,
                fontSize=10,
                textColor=colors.white,
                alignment=0,
                leading=10,  # 减少行高，避免表格过大
            ))])
            
            # 偶数行：结果分析和指导意见
            analysis = factor_data.get('analysis', '')
            advice = factor_data.get('advice', '')
            # ReportLab的Paragraph使用HTML格式，需要用<br/>代替\n
            content_text = f"◇ {analysis}<br/>◇ 指导建议：<br/>{advice}" if analysis or advice else ""
            detail_table_data.append([Paragraph(content_text, styles['Body'])])
        
        # 创建详细分析表格（允许跨页分割，避免强制换页）
        # splitByRow=1 允许表格跨页分割，repeatRows=0 不重复表头
        # changed
        # 表格总宽度调整为19cm
        detail_table = Table(detail_table_data, colWidths=[19 * cm], hAlign="LEFT", splitByRow=1, repeatRows=0)
        detail_table_style = [
            ('FONTNAME', (0, 0), (-1, -1), DEFAULT_CJK_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 9.5),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('TOPPADDING', (0, 0), (-1, -1), 3),  # 减少内边距，避免表格过大
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#dfe6ee")),
        ]
        
        # 设置奇数行的背景色
        for i in range(0, len(detail_table_data), 2):
            factor_code = factor_codes[i // 2]
            factor_data = second_level_scores.get(factor_code, {})
            level = factor_data.get('level', '低分')
            bg_color = color_map.get(level, color_map['低分'])
            detail_table_style.append(('BACKGROUND', (0, i), (0, i), bg_color))
        
        detail_table.setStyle(TableStyle(detail_table_style))
        story.append(detail_table)
        story.append(Spacer(1, 0.5 * cm))
        
        # 4. 空两行
        story.append(Spacer(1, 0.5 * cm))
        story.append(Spacer(1, 0.5 * cm))

    # # 因子分析
    # story.append(Paragraph("因子分析", styles["SectionHeader"]))
    
    # # TODO：纯文本打印， 处理分析文本，确保正确换行
    # if analysis_text:            
    #     # 按段落分割文本，处理多种分割符
    #     paragraphs = []
    #     # 先按双换行符分割
    #     for para in analysis_text.strip().split('\n\n'):
    #         if para.strip():
    #             # 检查是否包含单换行符，如果有则保留换行
    #             if '\n' in para:
    #                 # 包含换行符的段落，直接使用
    #                 paragraphs.append(para.strip())
    #             else:
    #                 # 不包含换行符的段落，按单换行符分割
    #                 sub_paras = para.split('\n')
    #                 for sub_para in sub_paras:
    #                     if sub_para.strip():
    #                         paragraphs.append(sub_para.strip())
        
    #     # 如果存在“项目等级表格”，先提取因子-等级映射
    #     factor_level_map: Dict[str, str] = {}
    #     for para in paragraphs:
    #         if _is_project_level_table(para):
    #             try:
    #                 factor_level_map.update(_parse_project_level_table(para))
    #             except Exception:
    #                 pass

    #     # 渲染段落
    #     for i, para in enumerate(paragraphs):
    #         if para.strip():
    #             # 检查是否是项目等级表格
    #             if _is_project_level_table(para):
    #                 # 渲染为表格
    #                 _render_project_level_table(story, para, styles)
    #             else:
    #                 # 保留换行符，使用<br/>标签
    #                 # 将单换行符替换为HTML换行标签
    #                 clean_para = para.replace('\n', '<br/>')
    #                 # 根据解析到的因子等级映射进行关键字高亮
    #                 clean_para = _highlight_text_by_levels(clean_para, factor_level_map)
                    
    #                 # 根据内容类型选择样式
    #                 if clean_para.startswith('◇') or clean_para.startswith('*注：') or clean_para.startswith('《'):
    #                     # 特殊格式使用小字体
    #                     story.append(Paragraph(clean_para, styles["BodySmall"]))
    #                 elif clean_para.startswith('高大禹') or clean_para.startswith('领导力测评') or clean_para.startswith('综合分析') or clean_para.startswith('测评人'):
    #                     # 重要信息使用大字体
    #                     story.append(Paragraph(clean_para, styles["BodyLarge"]))
    #                 else:
    #                     # 普通段落使用标准字体
    #                     story.append(Paragraph(clean_para, styles["Body"]))
                
    #             # 段落间距
    #             if i < len(paragraphs) - 1:  # 不是最后一个段落
    #                 story.append(Spacer(1, 0.18 * cm))

    # 添加书籍推荐部分
    if book_recommendation_text:
        story.append(Spacer(1, 0.5 * cm))
        story.append(Paragraph("个人成长及阅读推荐", styles["SectionHeader"]))
        story.append(Spacer(1, 0.2 * cm))
        story.append(Paragraph("基于您的测评结果，以下为给您推荐的相关书目：", styles["Body"]))
        story.append(Spacer(1, 0.3 * cm))
        
        # 解析书籍推荐文本
        lines = book_recommendation_text.strip().split('\n')
        books = []
        current_book = {}
        
        i = 0
        # 跳过开头的标题行
        while i < len(lines):
            line = lines[i].strip()
            if line.startswith('推荐书籍：'):
                # 如果已经有正在处理的书，先保存
                if current_book:
                    books.append(current_book)
                # 开始新书
                current_book = {
                    'book': line.replace('推荐书籍：', '').strip(),
                    'have_book': '',
                    'publish': '',
                    'author': '',
                    'about_author': '',
                    'reasons': [],
                    'lesson_name': '',
                    'lesson_online': ''
                }
            elif line.startswith('书籍链接：'):
                if current_book:
                    current_book['have_book'] = line.replace('书籍链接：', '').strip()
            elif line.startswith('出版社：'):
                if current_book:
                    current_book['publish'] = line.replace('出版社：', '').strip()
            elif line.startswith('作者：'):
                if current_book:
                    current_book['author'] = line.replace('作者：', '').strip()
            elif line.startswith('作者简介：'):
                if current_book:
                    current_book['about_author'] = line.replace('作者简介：', '').strip()
            elif line == '推荐理由：':
                # 开始收集推荐理由
                i += 1
                while i < len(lines):
                    reason_line = lines[i].strip()
                    # 如果遇到空行或新书的开始，停止收集
                    if not reason_line or reason_line.startswith('推荐书籍：'):
                        if reason_line.startswith('推荐书籍：'):
                            i -= 1  # 回退一行，因为下一行是新书的信息
                        break
                    # 如果遇到其他标签行，停止收集
                    if reason_line.startswith('出版社：') or reason_line.startswith('作者：') or reason_line.startswith('作者简介：') or reason_line.startswith('推荐课程：') or reason_line.startswith('课程链接：'):
                        i -= 1  # 回退一行
                        break
                    # 添加推荐理由
                    if current_book and reason_line:
                        current_book['reasons'].append(reason_line)
                    i += 1
            elif line.startswith('推荐课程：'):
                if current_book:
                    current_book['lesson_name'] = line.replace('推荐课程：', '').strip()
            elif line.startswith('课程链接：'):
                if current_book:
                    current_book['lesson_online'] = line.replace('课程链接：', '').strip()
            i += 1
        
        if current_book:
            books.append(current_book)
        
        # 调试日志：打印前几个书籍链接
        print(f"[DEBUG] Total books found: {len(books)}")
        for idx, book in enumerate(books[:5]):
            if book.get('have_book'):
                from urllib.parse import quote
                link_name = book['have_book']
                if not link_name.lower().endswith('.pdf'):
                    link_name += '.pdf'
                test_url = BOOK_URL_BASE + "preview/" + quote(link_name)
                # print(f"[DEBUG] Book {idx+1} ({book['book']}) link: {test_url}")
            else:
                print(f"[DEBUG] Book {idx+1} ({book['book']}) has no link")
        
        
        # 为每本书创建表格
        for book_idx, book in enumerate(books):
            # 第一行：书名（带超链接）
            book_title = book['book']
            have_book_title_name = book['have_book']
            if have_book_title_name:
                from urllib.parse import quote
                # 检查并添加 .pdf 后缀
                link_name = have_book_title_name
                if not link_name.lower().endswith('.pdf'):
                    link_name += '.pdf'
                book_url = BOOK_URL_BASE + "preview/" + quote(link_name)
                book_name_html = f'<b>推荐书籍：</b><a href="{book_url}" color="blue"><u>{book_title}</u></a>'
                # print("book_url: ", book_url)
            else:
                book_name_html = f'<b>推荐书籍：</b>{book_title}'
            
            book_name = Paragraph(book_name_html, ParagraphStyle(
                name="BookTitle",
                parent=styles["BodySmall"],
                fontSize=11,
                alignment=0,  # 左对齐
                spaceAfter=6
            ))
            
            # 第二行：出版社、作者、作者简介（用换行分隔）
            second_row_parts = []
            if book['publish']:
                second_row_parts.append(f"出版社：{book['publish']}")
            if book['author']:
                second_row_parts.append(f"作者：{book['author']}")
            if book['about_author']:
                second_row_parts.append(f"作者简介：{book['about_author']}")
            
            second_row_text = '<br/>'.join(second_row_parts) if second_row_parts else ''
            second_row = Paragraph(second_row_text, ParagraphStyle(
                name="BookInfo",
                parent=styles["BodySmall"],
                fontSize=9.5,
                alignment=0,
                spaceAfter=6
            ))
            
            # 第三行：推荐理由（每个理由换行）
            if book['reasons']:
                # 第一行：推荐理由标题
                reasons_parts = ['<b>推荐理由：</b>']
                # 每个理由前面加上项目符号（黑色圆点）
                for reason in book['reasons']:
                    reasons_parts.append(f'• {reason}')
                reasons_text = '<br/>'.join(reasons_parts)
            else:
                reasons_text = ''
            
            third_row = Paragraph(reasons_text, ParagraphStyle(
                name="BookReasons",
                parent=styles["BodySmall"],
                fontSize=9.5,
                alignment=0,
                spaceAfter=6 if book.get('lesson_name') or book.get('lesson_online') else 0
            ))
            
            # 第四行：课程推荐（如果有）
            table_rows = [
                [book_name],
                [second_row],
                [third_row]
            ]
            
            if book.get('lesson_name') or book.get('lesson_online'):
                lesson_parts = []
                if book.get('lesson_name'):
                    lesson_name = book['lesson_name']
                    lesson_online = book.get('lesson_online', '')
                    if lesson_online:
                        # 使用超链接，ReportLab使用<a>标签
                        lesson_parts.append(f'<b>推荐课程：</b><a href="{lesson_online}" color="blue"><u>{lesson_name}</u></a>')
                    else:
                        lesson_parts.append(f'<b>推荐课程：</b>{lesson_name}')
                elif book.get('lesson_online'):
                    lesson_parts.append(f'<b>课程链接：</b><a href="{book["lesson_online"]}" color="blue"><u>点击访问</u></a>')
                
                lesson_text = '<br/>'.join(lesson_parts)
                fourth_row = Paragraph(lesson_text, ParagraphStyle(
                    name="BookLesson",
                    parent=styles["BodySmall"],
                    fontSize=9.5,
                    alignment=0,
                    spaceAfter=0
                ))
                table_rows.append([fourth_row])
            
            # 创建表格
            table_data = table_rows
            
            # 表格总宽度调整为19cm
            table = Table(table_data, colWidths=[19 * cm], hAlign="LEFT")
            table_style = [
                ("FONTNAME", (0, 0), (-1, -1), DEFAULT_CJK_FONT),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dfe6ee")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0f4f8")),  # 第一行背景色
            ]
            table.setStyle(TableStyle(table_style))
            story.append(KeepTogether([table, Spacer(1, 0.4 * cm)]))




    # 添加特别说明
    special_text = """特别说明:
    以下说明与本测评报告正文一起构成本测评报告不可分割的统一整体：

    ◇ 本测评报告基于测评者的作答情况而获得，结果代表的是测评者的自我觉知。
    ◇ 本报告由系统自动生成，并不保证该报告未经修改。
    ◇ 本测评报告正文内容可能引发的与任何第三人之纠纷或冲突，本测评机构不承担任何法律责任。本测评机构亦不在此类纠纷或冲突中充当证人、调停人或其它形式之参与人。
    ◇ 本测评报告不得用于非法之目的，本测评机构不承担任何由此而发生或可能发生之法律责任。
    ◇ 本报告所包含的内容应为保密信息，因此应该得到妥善保存。一般情况下，本报告的有效期为6个月。如果测评者的生活或工作发生了重大变故，建议重新完成测评。

    当本测评报告打印、持有、出具、展示或以其它任何形式使用时，即表明本测评报告之持有人或接触人已审读、理解并同意以上各条款之规定。

    最终解释权归测评研发部门所有。
"""    
    
    if special_text:
        # story.append(Spacer(1, 0.5 * cm))
        para_list = special_text.split("\n")
        # 根据解析到的因子等级映射进行关键字高亮
        for para in para_list:
            story.append(Paragraph(para, styles["Body"]))

    # changed
    # # 生成PDF
    # doc = SimpleDocTemplate(
    #     output_path,
    #     pagesize=A4,
    #     leftMargin=1 * cm,
    #     rightMargin=1 * cm,
    #     topMargin=2.2 * cm,
    #     bottomMargin=2.2 * cm,
    #     title=title,
    # )
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=1 * cm,
        rightMargin=1 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.2 * cm,
        title=title,
    )
    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_header_footer(c, d, title),
        onLaterPages=lambda c, d: _draw_header_footer(c, d, title),
    )

    renderer.close()
    return filename


def main(grades, times):

    
    # 六个一级维度的详细分析
    try:
        from app_hr_agent.grades_score_leadership import main as grades_score_leadership_main
    except:
        from .app_hr_agent.grades_score_leadership import main as grades_score_leadership_main
    
    # 获取因子分析数据
    factor_analysis_data = grades_score_leadership_main(grades) if grades else {}
    # print("factor_analysis_data: ", factor_analysis_data)

    first_level_scores = factor_analysis_data["first_level_scores"]
    second_level_scores = factor_analysis_data["second_level_scores"]
    report_text = factor_analysis_data["report_text"]
    book_recommendation_text = factor_analysis_data["book_recommendation_text"]



    dimensions_score = {}
    pattern_str = ""
    
    # 一级维度名称映射
    first_level_names = {
        "A": "人格特质与自我发展",
        "B": "情境适配与战略决策",
        "C": "团队赋能与跨域协同",
        "D": "创新变革与价值创造",
        "E": "战略大局与政治素养",
        "F": "高效沟通与执行落地",
    }
    
    # 使用真实的first_level_scores数据
    first_level = {}
    for key, dim_name in first_level_names.items():
        if key in first_level_scores:
            first_level[dim_name] = first_level_scores[key]
    
    times_text = "测评作答时间：" + f"{float(times)/60:.1f}" + "分钟"
    # 可信度判定：C（3分）出现超过一半为“不可信”，否则“可信”
    c_count = grades.count(3)  # 假设1=A, 2=B, 3=C, 4=D, 5=E，且C=3
    truthful_text = "测评结果可信度：" + ("可信" if (c_count != len(grades) and times > len(grades))*2 else "可信度较低(作答速度过快)")
    
    person_info = f"""《央企领导力测评量表》由6大维度构成，每个大维度分别包含6项因子，单项因子最高可得6分，整体得分越高代表综合领导力越全面。

本量表紧扣近三年党中央、国务院对央企干部的核心要求，深入贯彻党的二十大、中央经济工作会议及国企改革深化提升行动部署，聚焦 “对党忠诚、勇于创新、治企有方、兴企有为、清正廉洁”20 字标准，立足央企 “国之大者” 的战略定位与 “科技创新、产业控制、安全支撑” 核心功能。旨在构建一套适配中国特色现代国有企业制度的科学测评工具，精准评估央企中层及以上管理者在高质量发展、新质生产力培育、产业链供应链安全、绿色转型等关键任务中的综合领导力。通过客观数据为人才评估、核心人才筛选、领导力发展规划及人才智能体建设提供支撑，助力央企打造政治过硬、能力突出、作风优良的高素质管理团队，推动国有资本和国有企业做强做优做大。

"""

    # 综合分析
    review_text = f"""{pattern_str}\n
◇ {times_text}
◇ {truthful_text}
"""

    report_text = {report_text}
    
    analysis_text = f"""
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
        "title": "领导力测评报告",
        "subtitle": "",
        "name": person_info, # 领导力测评报告简介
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
        "rose_chart_data": first_level,  # 能力维度评分数据，用于玫瑰图
        "rose_chart_colors": [  # 玫瑰图颜色列表（按维度顺序）
            '#C12E34',  # 人格特质与自我发展
            '#E7B600',  # 情境适配与战略决策
            '#0098D9',  # 团队赋能与跨域协同
            '#2B811C',  # 创新变革与价值创造
            '#015EAB',  # 战略大局与政治素养
            '#349CA9'   # 高效沟通与执行落地
        ]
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
            name=test_data["name"], # 领导力测评报告简介
            review_text=test_data["review_text"],
            analysis_text=test_data["analysis_text"],
            scores=scores_sum,
            grades=grades,
            image_url=None,
            radar_option=test_data["radar_option"],
            chord_option=test_data["chord_option"],
            evaluation_chord_option=None,  # 已移除，因为无法正常显示
            rose_chart_data=test_data["rose_chart_data"],
            rose_chart_colors=test_data["rose_chart_colors"],
            second_level_scores=second_level_scores,
            book_recommendation_text=book_recommendation_text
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
    grades = [
        1, 1, 1, 1, 1, 1, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 
        5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
        5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
        5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
        5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
        5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
        5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
        5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
        1, 1, 1, 1, 1, 1, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3,
        5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5
    ]
    times = 80
    # TODO
    # 测评人在充实感、成长发展、挑战等因子的得分上明显超过测评群组均值，在自主权、帮助客户等因子的得分略低于测评群组均值，需关注。
    #     综合分析
    # 个人总评分：110     
    main(grades, times)