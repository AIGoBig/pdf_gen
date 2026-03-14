import os
import secrets
from urllib.parse import quote, unquote
from fastapi import APIRouter, HTTPException, Request, Form, Cookie
from fastapi.responses import HTMLResponse, StreamingResponse, RedirectResponse
from typing import List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BOOKS_DIR = os.path.join(BASE_DIR, "books")

router = APIRouter(prefix="/pdf_review", tags=["PDF Review"])

# 密码配置（默认密码，可以通过环境变量修改）
PDF_REVIEW_PASSWORD = os.getenv("PDF_REVIEW_PASSWORD", "pdf2025")
# 存储已认证的token（实际应用中应使用Redis或数据库）
authenticated_tokens = set()


def get_pdf_files() -> List[str]:
    """获取 books 文件夹中的所有 PDF 文件"""
    if not os.path.exists(BOOKS_DIR):
        return []
    
    pdf_files = []
    for filename in os.listdir(BOOKS_DIR):
        if filename.lower().endswith('.pdf'):
            pdf_files.append(filename)
    return sorted(pdf_files)


def get_base_url(request: Request) -> str:
    """获取基础URL (尝试处理 HTTPS 代理情况)"""
    # 优先检测 X-Forwarded-Proto 头部
    proto = request.headers.get("x-forwarded-proto", "http")
    base_url = str(request.base_url).rstrip("/")
    
    # 如果检测到请求是通过 https 转发的，但 base_url 还是 http，则进行替换
    if proto == "https" and base_url.startswith("http://"):
        base_url = base_url.replace("http://", "https://", 1)
        
    print(f"[DEBUG] Proto: {proto}")
    print(f"[DEBUG] Base URL: {base_url}")
    print(f"[DEBUG] Request Headers Host: {request.headers.get('host', 'N/A')}")
    return base_url


def verify_token(token: Optional[str]) -> bool:
    """验证访问token"""
    result = token is not None and token in authenticated_tokens
    print(f"[Verify Token] Token present: {token is not None}, Valid: {result}, Total tokens: {len(authenticated_tokens)}")
    return result


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: Optional[str] = None):
    """登录页面"""
    print(f"[Login Page] ========== LOGIN PAGE REQUEST ==========")
    print(f"[Login Page] Request URL: {request.url}")
    print(f"[Login Page] Request method: {request.method}")
    print(f"[Login Page] Error parameter: {error}")
    print(f"[Login Page] Query params: {dict(request.query_params)}")
    base_url = get_base_url(request)
    print(f"[Login Page] Base URL: {base_url}")
    
    html_content = f"""
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>PDF 预览 - 登录</title>
        <style>
            * {{
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }}
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
                justify-content: center;
                padding: 20px;
            }}
            .login-container {{
                background: white;
                border-radius: 16px;
                box-shadow: 0 10px 40px rgba(0,0,0,0.3);
                padding: 40px;
                max-width: 400px;
                width: 100%;
            }}
            .login-header {{
                text-align: center;
                margin-bottom: 30px;
            }}
            .login-header h1 {{
                font-size: 2em;
                color: #333;
                margin-bottom: 10px;
            }}
            .login-header p {{
                color: #666;
                font-size: 0.95em;
            }}
            .form-group {{
                margin-bottom: 20px;
            }}
            .form-group label {{
                display: block;
                margin-bottom: 8px;
                color: #333;
                font-weight: 500;
            }}
            .form-group input {{
                width: 100%;
                padding: 12px 15px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                font-size: 1em;
                transition: border-color 0.3s;
            }}
            .form-group input:focus {{
                outline: none;
                border-color: #667eea;
            }}
            .error-message {{
                background: #fee;
                color: #c33;
                padding: 12px;
                border-radius: 8px;
                margin-bottom: 20px;
                font-size: 0.9em;
                border: 1px solid #fcc;
            }}
            .submit-btn {{
                width: 100%;
                padding: 14px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 1.1em;
                font-weight: 600;
                cursor: pointer;
                transition: transform 0.2s, box-shadow 0.2s;
            }}
            .submit-btn:hover {{
                transform: translateY(-2px);
                box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
            }}
            .submit-btn:active {{
                transform: translateY(0);
            }}
        </style>
    </head>
    <body>
        <div class="login-container">
            <div class="login-header">
                <h1>🔐 访问验证</h1>
                <p>请输入密码以访问 PDF 预览</p>
            </div>
            {"<div class='error-message'>" + error + "</div>" if error else ""}
            <form method="post" action="/pdf_review/login">
                <div class="form-group">
                    <label for="password">密码</label>
                    <input type="password" id="password" name="password" required autofocus>
                </div>
                <button type="submit" class="submit-btn">登录</button>
            </form>
        </div>
    </body>
    </html>
    """
    print(f"[Login Page] HTML content length: {len(html_content)}")
    return HTMLResponse(content=html_content)


@router.get("/test")
async def test_route():
    """测试路由"""
    return {"message": "PDF Review router is working", "status": "ok"}


@router.post("/login")
async def login(request: Request, password: str = Form(...)):
    """处理登录请求"""
    print(f"[Login POST] Password received")
    print(f"[Login POST] Password match: {password == PDF_REVIEW_PASSWORD}")
    
    if password == PDF_REVIEW_PASSWORD:
        # 生成token
        token = secrets.token_urlsafe(32)
        authenticated_tokens.add(token)
        
        # 重定向到列表页面，设置cookie (使用相对路径更为稳妥)
        response = RedirectResponse(url="/pdf_review/", status_code=303)
        response.set_cookie(key="pdf_review_token", value=token, httponly=True, max_age=3600*24)  # 24小时有效
        return response
    else:
        return RedirectResponse(url="/pdf_review/login?error=密码错误", status_code=303)


@router.get("/", response_class=HTMLResponse)
@router.get("", response_class=HTMLResponse)  # 同时处理带斜杠和不带斜杠的请求
async def pdf_list_page(request: Request, pdf_review_token: Optional[str] = Cookie(None)):
    """PDF 列表页面（需要认证）"""
    # 打印调试信息
    print(f"[PDF List] Request received: {request.url}")
    print(f"[PDF List] Token: {pdf_review_token}")
    print(f"[PDF List] Token valid: {verify_token(pdf_review_token)}")
    
    # 验证token
    if not verify_token(pdf_review_token):
        base_url = get_base_url(request)
        # 使用相对路径而不是绝对路径，避免协议/域名问题
        login_url = "/pdf_review/login"
        print(f"[PDF List] Redirecting to: {login_url} (base_url: {base_url})")
        return RedirectResponse(url=login_url, status_code=303)
    
    pdf_files = get_pdf_files()
    base_url = get_base_url(request)
    
    # 打印地址信息
    print(f"[PDF List] Base URL: {base_url}")
    print(f"[PDF List] PDF Files Count: {len(pdf_files)}")
    
    html_content = f"""
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>PDF 预览中心</title>
        <style>
            * {{
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }}
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }}
            .container {{
                max-width: 1200px;
                margin: 0 auto;
                background: white;
                border-radius: 12px;
                box-shadow: 0 10px 40px rgba(0,0,0,0.2);
                overflow: hidden;
            }}
            .header {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 30px;
                text-align: center;
                position: relative;
            }}
            .header::before {{
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: url('data:image/svg+xml,<svg width="100" height="100" xmlns="http://www.w3.org/2000/svg"><defs><pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M 20 0 L 0 0 0 20" fill="none" stroke="rgba(255,255,255,0.1)" stroke-width="1"/></pattern></defs><rect width="100" height="100" fill="url(%23grid)"/></svg>');
                opacity: 0.3;
            }}
            .header-content {{
                position: relative;
                z-index: 1;
            }}
            .header h1 {{
                font-size: 2em;
                margin-bottom: 10px;
                text-shadow: 0 2px 4px rgba(0,0,0,0.2);
            }}
            .header p {{
                opacity: 0.9;
                font-size: 1.1em;
            }}
            .pdf-list {{
                padding: 30px;
            }}
            .pdf-list h2 {{
                color: #333;
                margin-bottom: 20px;
                font-size: 1.5em;
            }}
            .pdf-item {{
                background: #f8f9fa;
                border: 2px solid #e9ecef;
                border-radius: 8px;
                padding: 20px;
                margin-bottom: 15px;
                transition: all 0.3s ease;
                cursor: pointer;
            }}
            .pdf-item:hover {{
                border-color: #667eea;
                box-shadow: 0 4px 12px rgba(102, 126, 234, 0.2);
                transform: translateY(-2px);
            }}
            .pdf-item h3 {{
                color: #333;
                margin-bottom: 8px;
                font-size: 1.2em;
            }}
            .pdf-item p {{
                color: #666;
                font-size: 0.9em;
            }}
            .preview-btn {{
                display: inline-block;
                margin-top: 10px;
                padding: 10px 20px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                text-decoration: none;
                border-radius: 6px;
                font-weight: 500;
                transition: all 0.3s ease;
            }}
            .preview-btn:hover {{
                transform: scale(1.05);
                box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
            }}
            .empty-state {{
                text-align: center;
                padding: 60px 20px;
                color: #666;
            }}
            .empty-state svg {{
                width: 100px;
                height: 100px;
                margin-bottom: 20px;
                opacity: 0.5;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <div class="header-content">
                    <h1>📚 PDF 预览中心</h1>
                    <p>选择要预览的 PDF 文件</p>
                </div>
            </div>
            <div class="pdf-list">
                <h2>可用文件</h2>
                {"".join([
                    f'''
                    <div class="pdf-item">
                        <h3>{filename}</h3>
                        <p>点击下方按钮预览此 PDF 文件</p>
                        <a href="/pdf_review/preview/{quote(filename)}" class="preview-btn" target="_blank">预览 PDF</a>
                    </div>
                    '''
                    for filename in pdf_files
                ]) if pdf_files else '''
                    <div class="empty-state">
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                        </svg>
                        <h3>暂无 PDF 文件</h3>
                        <p>请将 PDF 文件放入 books 文件夹中</p>
                    </div>
                '''}
            </div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@router.get("/preview/{filename}", response_class=HTMLResponse)
async def pdf_preview_page(filename: str, request: Request):
    """PDF 预览页面（无需认证）"""
    # 解码文件名
    filename = unquote(filename)
    
    # 安全检查
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="非法文件名")
    
    if not filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="仅支持 PDF 文件")
    
    file_path = os.path.join(BOOKS_DIR, filename)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")
    
    base_url = get_base_url(request)
    pdf_url = f"/pdf_review/stream/{quote(filename)}"
    
    # 打印地址信息
    print(f"[PDF Preview] Base URL: {base_url}")
    print(f"[PDF Preview] PDF URL: {pdf_url}")
    print(f"[PDF Preview] Filename: {filename}")
    
    html_content = f"""
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>预览: {filename}</title>
        <style>
            * {{
                margin: 0;
                padding: 0;
                box-sizing: border-box;
                -webkit-user-select: none;
                -moz-user-select: none;
                -ms-user-select: none;
                user-select: none;
            }}
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                background: #525252;
                height: 100vh;
                display: flex;
                flex-direction: column;
                overflow: hidden;
            }}
            .header {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 20px 30px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                box-shadow: 0 4px 20px rgba(0,0,0,0.3);
                flex-shrink: 0;
                position: relative;
                overflow: hidden;
            }}
            .header::before {{
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: url('data:image/svg+xml,<svg width="100" height="100" xmlns="http://www.w3.org/2000/svg"><defs><pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M 20 0 L 0 0 0 20" fill="none" stroke="rgba(255,255,255,0.1)" stroke-width="1"/></pattern></defs><rect width="100" height="100" fill="url(%23grid)"/></svg>');
                opacity: 0.3;
            }}
            .header-content {{
                position: relative;
                z-index: 1;
                flex: 1;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }}
            .header-left {{
                display: flex;
                align-items: center;
                gap: 15px;
            }}
            .header-icon {{
                font-size: 2em;
                filter: drop-shadow(0 2px 4px rgba(0,0,0,0.2));
            }}
            .header-title {{
                display: flex;
                flex-direction: column;
            }}
            .header-title h1 {{
                font-size: 1.4em;
                font-weight: 600;
                margin: 0;
                text-shadow: 0 2px 4px rgba(0,0,0,0.2);
            }}
            .header-title .subtitle {{
                font-size: 0.85em;
                opacity: 0.9;
                margin-top: 4px;
                font-weight: 400;
            }}
            .header-info {{
                display: flex;
                align-items: center;
                gap: 20px;
                font-size: 0.9em;
            }}
            .info-item {{
                display: flex;
                align-items: center;
                gap: 6px;
                background: rgba(255,255,255,0.15);
                padding: 8px 15px;
                border-radius: 20px;
                backdrop-filter: blur(10px);
            }}
            .info-item-icon {{
                font-size: 1.1em;
            }}
            .pdf-container {{
                flex: 1;
                overflow: auto;
                position: relative;
                background: linear-gradient(180deg, #3a3a3a 0%, #525252 100%);
            }}
            .pdf-container::-webkit-scrollbar {{
                width: 12px;
            }}
            .pdf-container::-webkit-scrollbar-track {{
                background: rgba(0,0,0,0.2);
            }}
            .pdf-container::-webkit-scrollbar-thumb {{
                background: rgba(255,255,255,0.3);
                border-radius: 6px;
            }}
            .pdf-container::-webkit-scrollbar-thumb:hover {{
                background: rgba(255,255,255,0.5);
            }}
            #pdf-canvas-container {{
                display: flex;
                flex-direction: column;
                align-items: center;
                padding: 30px 20px;
                max-width: 1200px;
                margin: 0 auto;
            }}
            .page-wrapper {{
                position: relative;
                margin-bottom: 30px;
                transition: transform 0.3s ease;
            }}
            .page-wrapper:hover {{
                transform: translateY(-2px);
            }}
            canvas {{
                max-width: 100%;
                height: auto;
                box-shadow: 0 8px 32px rgba(0,0,0,0.4), 
                            0 2px 8px rgba(0,0,0,0.2);
                margin: 0;
                background: white;
                border-radius: 4px;
                display: block;
            }}
            .page-number {{
                position: absolute;
                bottom: -25px;
                left: 50%;
                transform: translateX(-50%);
                background: rgba(0,0,0,0.6);
                color: white;
                padding: 6px 15px;
                border-radius: 15px;
                font-size: 0.85em;
                font-weight: 500;
                backdrop-filter: blur(10px);
                box-shadow: 0 2px 8px rgba(0,0,0,0.3);
            }}
            .loading {{
                position: fixed;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                color: white;
                font-size: 1.2em;
                text-align: center;
                z-index: 10000;
                background: rgba(0,0,0,0.85);
                padding: 40px 50px;
                border-radius: 16px;
                backdrop-filter: blur(20px);
                box-shadow: 0 8px 32px rgba(0,0,0,0.5);
                min-width: 280px;
            }}
            .spinner {{
                border: 4px solid rgba(255,255,255,0.2);
                border-top: 4px solid #667eea;
                border-right: 4px solid #764ba2;
                border-radius: 50%;
                width: 50px;
                height: 50px;
                animation: spin 0.8s linear infinite;
                margin: 0 auto 20px;
            }}
            .progress-bar {{
                width: 240px;
                height: 6px;
                background: rgba(255,255,255,0.2);
                border-radius: 3px;
                margin: 15px auto 10px;
                overflow: hidden;
                box-shadow: inset 0 2px 4px rgba(0,0,0,0.2);
            }}
            .progress-fill {{
                height: 100%;
                background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
                width: 0%;
                transition: width 0.3s ease;
                box-shadow: 0 0 10px rgba(102, 126, 234, 0.5);
            }}
            .progress-text {{
                font-size: 0.9em;
                opacity: 0.9;
                margin-top: 8px;
            }}
            @keyframes spin {{
                0% {{ transform: rotate(0deg); }}
                100% {{ transform: rotate(360deg); }}
            }}
            .page-loading {{
                min-height: 200px;
                display: flex;
                align-items: center;
                justify-content: center;
                color: #999;
                font-size: 0.9em;
            }}
            .watermark {{
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                pointer-events: none;
                z-index: 9999;
                background: repeating-linear-gradient(
                    45deg,
                    transparent,
                    transparent 100px,
                    rgba(255,255,255,0.03) 100px,
                    rgba(255,255,255,0.03) 200px
                );
            }}
            /* 响应式设计 */
            @media (max-width: 768px) {{
                .header {{
                    padding: 15px 20px;
                }}
                .header-content {{
                    flex-direction: column;
                    gap: 15px;
                    align-items: flex-start;
                }}
                .header-left {{
                    width: 100%;
                }}
                .header-title h1 {{
                    font-size: 1.1em;
                    word-break: break-all;
                }}
                .header-info {{
                    width: 100%;
                    justify-content: space-between;
                    flex-wrap: wrap;
                    gap: 10px;
                }}
                .info-item {{
                    font-size: 0.85em;
                    padding: 6px 12px;
                }}
                #pdf-canvas-container {{
                    padding: 20px 10px;
                }}
                .page-wrapper {{
                    margin-bottom: 25px;
                }}
                .loading {{
                    padding: 30px 30px;
                    min-width: 240px;
                }}
            }}
            
            /* 页面加载动画 */
            @keyframes fadeInUp {{
                from {{
                    opacity: 0;
                    transform: translateY(20px);
                }}
                to {{
                    opacity: 1;
                    transform: translateY(0);
                }}
            }}
            .page-wrapper {{
                animation: fadeInUp 0.5s ease-out;
            }}
            
            /* 阻止打印 */
            @media print {{
                * {{
                    display: none !important;
                }}
                body::before {{
                    content: "此文档禁止打印";
                    display: block !important;
                    font-size: 24px;
                    text-align: center;
                    padding: 50px;
                }}
            }}
        </style>
    </head>
    <body>
        <div class="watermark"></div>
        <div class="header">
            <div class="header-content">
                <div class="header-left">
                    <div class="header-icon">📄</div>
                    <div class="header-title">
                        <h1>{filename}</h1>
                        <span class="subtitle">PDF 文档预览</span>
                    </div>
                </div>
                <div class="header-info">
                    <div class="info-item" id="page-info">
                        <span class="info-item-icon">📑</span>
                        <span>加载中...</span>
                    </div>
                    <div class="info-item" id="file-size">
                        <span class="info-item-icon">💾</span>
                        <span>预览模式</span>
                    </div>
                </div>
            </div>
        </div>
        <div class="pdf-container">
            <div id="loading" class="loading">
                <div class="spinner"></div>
                <div>正在加载 PDF 文档...</div>
                <div class="progress-bar">
                    <div class="progress-fill"></div>
                </div>
                <div class="progress-text" id="progress-text">0%</div>
            </div>
            <div id="pdf-canvas-container"></div>
        </div>
        <!-- 预加载 PDF.js 资源 -->
        <link rel="preload" href="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js" as="script">
        <link rel="preload" href="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js" as="script">
        <script src="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js"></script>
        <script>
            // 配置 PDF.js worker（使用更快的CDN）
            pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
            
            const pdfUrl = "{pdf_url}";
            const container = document.getElementById('pdf-canvas-container');
            const loading = document.getElementById('loading');
            let pdfDoc = null;
            let currentPage = 1;
            let isRendering = false;
            let pageRenderingQueue = [];
            let simulatedProgress = 0;
            let progressInterval = null;
            
            // 更新加载进度
            function updateProgress(current, total) {{
                const progressFill = document.querySelector('.progress-fill');
                const progressText = document.getElementById('progress-text');
                const pageInfo = document.getElementById('page-info');
                
                if (total > 0) {{
                    // 计算实际进度：PDF加载占30%，页面渲染占70%
                    const pdfLoadProgress = 30; // PDF文档加载完成后的基础进度
                    const renderProgress = (current / total) * 70; // 页面渲染进度
                    const percent = Math.min(100, Math.round(pdfLoadProgress + renderProgress));
                    
                    if (progressFill) {{
                        progressFill.style.width = percent + '%';
                    }}
                    
                    if (progressText) {{
                        progressText.textContent = percent + '%';
                    }}
                    
                    if (pageInfo) {{
                        pageInfo.innerHTML = '<span class="info-item-icon">📑</span><span>' + current + ' / ' + total + ' 页</span>';
                    }}
                }}
            }}
            
            // 模拟进度动画（确保进度条有变化）
            function startSimulatedProgress() {{
                if (progressInterval) return;
                
                progressInterval = setInterval(function() {{
                    const progressFill = document.querySelector('.progress-fill');
                    const progressText = document.getElementById('progress-text');
                    
                    if (progressFill && progressText) {{
                        const currentWidth = parseFloat(progressFill.style.width) || 0;
                        // 如果进度小于90%，缓慢增加
                        if (currentWidth < 90) {{
                            simulatedProgress = Math.min(90, currentWidth + 0.5);
                            progressFill.style.width = simulatedProgress + '%';
                            progressText.textContent = Math.round(simulatedProgress) + '%';
                        }}
                    }}
                }}, 100);
            }}
            
            // 停止模拟进度
            function stopSimulatedProgress() {{
                if (progressInterval) {{
                    clearInterval(progressInterval);
                    progressInterval = null;
                }}
            }}
            
            // 渲染单页（优化版本）
            function renderPage(pageNum) {{
                if (isRendering && pageNum !== 1) {{
                    pageRenderingQueue.push(pageNum);
                    return;
                }}
                
                isRendering = true;
                pdfDoc.getPage(pageNum).then(function(page) {{
                    // 根据屏幕宽度自适应缩放
                    const containerWidth = container.clientWidth || window.innerWidth;
                    const viewport = page.getViewport({{ scale: 1.0 }});
                    const scale = Math.min(1.5, (containerWidth - 40) / viewport.width);
                    const scaledViewport = page.getViewport({{ scale: scale }});
                    
                    // 创建页面包装器
                    const pageWrapper = document.createElement('div');
                    pageWrapper.className = 'page-wrapper';
                    
                    const canvas = document.createElement('canvas');
                    const context = canvas.getContext('2d');
                    canvas.height = scaledViewport.height;
                    canvas.width = scaledViewport.width;
                    canvas.style.maxWidth = '100%';
                    canvas.style.height = 'auto';
                    canvas.setAttribute('data-page', pageNum);
                    
                    // 添加页码标签
                    const pageNumber = document.createElement('div');
                    pageNumber.className = 'page-number';
                    pageNumber.textContent = '第 ' + pageNum + ' 页';
                    
                    pageWrapper.appendChild(canvas);
                    pageWrapper.appendChild(pageNumber);
                    
                    const renderContext = {{
                        canvasContext: context,
                        viewport: scaledViewport
                    }};
                    
                    const renderTask = page.render(renderContext);
                    renderTask.promise.then(function() {{
                        container.appendChild(pageWrapper);
                        
                        isRendering = false;
                        
                        // 第一页渲染完成后立即隐藏加载提示
                        if (pageNum === 1) {{
                            loading.style.display = 'none';
                            stopSimulatedProgress();
                        }}
                        
                        // 更新进度（后台更新，不显示给用户）
                        updateProgress(pageNum, pdfDoc.numPages);
                        
                        // 如果还有待渲染的页面，继续渲染
                        if (pageRenderingQueue.length > 0) {{
                            const nextPage = pageRenderingQueue.shift();
                            setTimeout(function() {{
                                renderPage(nextPage);
                            }}, 50);
                        }}
                    }});
                }}).catch(function(error) {{
                    console.error('页面渲染错误:', error);
                    isRendering = false;
                    if (pageRenderingQueue.length > 0) {{
                        const nextPage = pageRenderingQueue.shift();
                        renderPage(nextPage);
                    }}
                }});
            }}
            
            // 开始模拟进度动画
            startSimulatedProgress();
            
            // 初始进度显示
            updateProgress(0, 1);
            
            // 加载 PDF 文档（优化配置以提高加载速度）
            const loadingTask = pdfjsLib.getDocument({{
                url: pdfUrl,
                cMapUrl: 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/cmaps/',
                cMapPacked: true,
                withCredentials: false,
                disableAutoFetch: false,
                disableStream: false,
                disableRange: false
            }});
            
            // 监听加载进度
            loadingTask.onProgress = function(progress) {{
                if (progress.total > 0) {{
                    const percent = Math.round((progress.loaded / progress.total) * 30); // PDF加载占30%
                    const progressFill = document.querySelector('.progress-fill');
                    const progressText = document.getElementById('progress-text');
                    if (progressFill) {{
                        progressFill.style.width = percent + '%';
                    }}
                    if (progressText) {{
                        progressText.textContent = percent + '%';
                    }}
                }}
            }};
            
            loadingTask.promise.then(function(pdf) {{
                pdfDoc = pdf;
                
                // PDF加载完成，进度到30%
                updateProgress(0, pdf.numPages);
                
                // 更新页面信息
                const pageInfo = document.getElementById('page-info');
                if (pageInfo) {{
                    pageInfo.innerHTML = '<span class="info-item-icon">📑</span><span>共 ' + pdf.numPages + ' 页</span>';
                }}
                
                // 立即渲染第一页（优先显示）
                renderPage(1);
                
                // 然后逐步渲染其他页面（延迟渲染，避免阻塞第一页显示）
                function renderNextPages() {{
                    if (currentPage < pdf.numPages) {{
                        currentPage++;
                        renderPage(currentPage);
                        
                        // 使用较短的延迟，快速渲染后续页面
                        if (currentPage < pdf.numPages) {{
                            setTimeout(renderNextPages, 50);
                        }}
                    }}
                }}
                
                // 第一页渲染后立即开始渲染后续页面
                setTimeout(function() {{
                    renderNextPages();
                }}, 100);
                
            }}).catch(function(error) {{
                loading.innerHTML = '<div style="color: #ff6b6b;">加载失败，请重试</div>';
                console.error('PDF 加载错误:', error);
            }});
            
            // ========== 防护措施 ==========
            
            // 1. 禁用右键菜单
            document.addEventListener('contextmenu', function(e) {{
                e.preventDefault();
                e.stopPropagation();
                return false;
            }}, true);
            
            // 2. 禁用文本选择
            document.addEventListener('selectstart', function(e) {{
                e.preventDefault();
                return false;
            }});
            
            document.addEventListener('dragstart', function(e) {{
                e.preventDefault();
                return false;
            }});
            
            // 3. 禁用所有打印相关的快捷键
            document.addEventListener('keydown', function(e) {{
                // Ctrl+P (打印)
                if (e.ctrlKey && (e.key === 'p' || e.key === 'P')) {{
                    e.preventDefault();
                    e.stopPropagation();
                    alert('此文档禁止打印');
                    return false;
                }}
                // Ctrl+S (保存)
                if (e.ctrlKey && (e.key === 's' || e.key === 'S')) {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
                // Ctrl+A (全选)
                if (e.ctrlKey && (e.key === 'a' || e.key === 'A')) {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
                // Ctrl+C (复制)
                if (e.ctrlKey && (e.key === 'c' || e.key === 'C')) {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
                // Ctrl+V (粘贴)
                if (e.ctrlKey && (e.key === 'v' || e.key === 'V')) {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
                // F12 (开发者工具)
                if (e.key === 'F12') {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
                // Ctrl+Shift+I (开发者工具)
                if (e.ctrlKey && e.shiftKey && (e.key === 'I' || e.key === 'i')) {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
                // Ctrl+Shift+J (控制台)
                if (e.ctrlKey && e.shiftKey && (e.key === 'J' || e.key === 'j')) {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
                // Ctrl+U (查看源代码)
                if (e.ctrlKey && (e.key === 'u' || e.key === 'U')) {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
                // Print Screen
                if (e.key === 'PrintScreen') {{
                    e.preventDefault();
                    e.stopPropagation();
                    return false;
                }}
            }}, true);
            
            // 4. 阻止打印对话框
            window.addEventListener('beforeprint', function(e) {{
                e.preventDefault();
                alert('此文档禁止打印');
                return false;
            }});
            
            // 5. 阻止打印事件
            window.matchMedia('print').addListener(function(media) {{
                if (media.matches) {{
                    alert('此文档禁止打印');
                    window.location.reload();
                }}
            }});
            
            // 6. 禁用拖拽
            document.addEventListener('dragover', function(e) {{
                e.preventDefault();
                return false;
            }});
            
            document.addEventListener('drop', function(e) {{
                e.preventDefault();
                return false;
            }});
            
            // 7. 阻止截图（通过禁用 PrintScreen）
            document.addEventListener('keyup', function(e) {{
                if (e.key === 'PrintScreen') {{
                    navigator.clipboard.writeText('');
                    alert('截图功能已禁用');
                }}
            }});
            
            // 8. 禁用开发者工具（通过检测控制台）
            let devtools = {{open: false}};
            const element = new Image();
            Object.defineProperty(element, 'id', {{
                get: function() {{
                    devtools.open = true;
                    alert('开发者工具已禁用');
                    return '';
                }}
            }});
            setInterval(function() {{
                devtools.open = false;
                console.log(element);
                if (devtools.open) {{
                    window.location.reload();
                }}
            }}, 1000);
            
            // 9. 阻止通过菜单打印
            document.addEventListener('keydown', function(e) {{
                // Alt+File menu (某些浏览器)
                if (e.altKey && e.key === 'F') {{
                    e.preventDefault();
                    return false;
                }}
            }});
            
            // 10. 禁用鼠标中键
            document.addEventListener('mousedown', function(e) {{
                if (e.button === 1) {{
                    e.preventDefault();
                    return false;
                }}
            }});
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@router.get("/stream/{filename}")
async def stream_pdf(filename: str):
    """流式传输 PDF 文件（用于预览，不提供下载）"""
    # 安全检查
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="非法文件名")
    
    if not filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="仅支持 PDF 文件")
    
    file_path = os.path.join(BOOKS_DIR, filename)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")
    
    def iterfile():
        """生成器函数，逐块读取文件"""
        with open(file_path, mode="rb") as file_like:
            yield from file_like
    
    # HTTP 响应头必须使用 latin-1 编码
    # 对于包含中文的文件名，使用 RFC 5987 格式进行编码
    # 格式: filename*=UTF-8''encoded_filename
    encoded_filename = quote(filename.encode('utf-8'), safe='')
    # 使用 RFC 5987 格式，整个字符串必须是 latin-1 兼容的
    content_disposition = f"inline; filename*=UTF-8''{encoded_filename}"
    
    # 设置响应头，阻止直接下载和缓存
    headers = {
        "Content-Type": "application/pdf",
        "Content-Disposition": content_disposition,  # inline 而不是 attachment
        # 防止内容类型嗅探
        "X-Content-Type-Options": "nosniff",
        # 禁用缓存，防止通过缓存下载
        "Cache-Control": "no-store, no-cache, must-revalidate, private",
        "Pragma": "no-cache",
        "Expires": "0",
        # 防止嵌入到其他网站（XSS保护）
        "X-Frame-Options": "SAMEORIGIN",
        # 额外的安全头
        "X-Download-Options": "noopen",
    }
    
    return StreamingResponse(
        iterfile(),
        media_type="application/pdf",
        headers=headers
    )


@router.get("/api/list")
async def list_pdfs():
    """API: 获取 PDF 文件列表"""
    pdf_files = get_pdf_files()
    return {"files": pdf_files, "count": len(pdf_files)}
