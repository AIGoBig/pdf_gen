# PDF Generator Demo API

使用 FastAPI + ReportLab + pyecharts 生成 PDF。

## 🚀 快速启动与测试 (推荐)

项目提供了一个全能脚本 `dev_guide.sh`，集成了启动、停止、状态检查和接口测试功能。

```bash
# 1. 查看帮助
./dev_guide.sh

# 2. 前台启动开发服务器 (支持热重载)
./dev_guide.sh run

# 3. 后台启动生产模式
./dev_guide.sh start

# 4. 检查服务状态
./dev_guide.sh status

# 5. 执行接口测试 (基础 / 团队调研)
./dev_guide.sh test
./dev_guide.sh test_group
```

## 特殊说明


source bin/activate && which python

### 内网requirements安装方式

pip3 install -r requirements.txt -i http://devpi.11.11.77.81.nip.io/root/pypi/+simple --trusted-host devpi.11.11.77.81.nip.io --break-system-packages


pip3 install selenium -i http://devpi.11.11.77.81.nip.io/root/pypi/+simple --trusted-host devpi.11.11.77.81.nip.io --break-system-packages

内网IP：10.245.3.72


### 下载地址
https://ibdfimaidalm.jla.petrotech.cnpc/download/report_17d3bdabf285.pdf 
（当前出现playwright相关报错）

### 测试脚本

```
curl -X POST "http://localhost:8080/generate" -H "Content-Type: application/json" -d '{"title": "图表测试报告", "subtitle": "使用pyecharts内置截图功能", "name": "测试用户", "scores": [{"label": "功能测试", "score": 95.0}], "radar_option": {"title": {"text": "性能雷达图", "subtext": "系统性能评估"}, "polar": [{"indicator": [{"text": "性能", "max": 100}, {"text": "稳定性", "max": 100}, {"text": "安全性", "max": 100}, {"text": "易用性", "max": 100}], "radius": 120}], "series": [{"name": "当前系统", "type": "radar", "data": [{"value": [85, 90, 88, 82], "name": "当前状态"}]}]}, "chord_option": {"title": {"text": "服务关系图", "subtext": "微服务依赖关系"}, "nodes": [{"id": "API网关", "name": "API网关", "category": 0}, {"id": "用户服务", "name": "用户服务", "category": 1}, {"id": "订单服务", "name": "订单服务", "category": 1}, {"id": "支付服务", "name": "支付服务", "category": 1}], "links": [{"source": "API网关", "target": "用户服务", "value": 30}, {"source": "API网关", "target": "订单服务", "value": 35}, {"source": "API网关", "target": "支付服务", "value": 25}, {"source": "用户服务", "target": "订单服务", "value": 20}, {"source": "订单服务", "target": "支付服务", "value": 15}], "categories": [{"name": "网关层"}, {"name": "业务服务"}]}}'
```


### 测试脚本

去除"image_url": "https://picsum.photos/800/400",

``` bash
curl -X POST "http://localhost:8080/generate" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "企业架构分析报告",
    "subtitle": "系统性能评估与架构关系分析",
    "name": "技术架构师",
    "scores": [
      {"label": "系统可用性", "score": 95.5},
      {"label": "性能表现", "score": 88.2},
      {"label": "安全性", "score": 92.8},
      {"label": "可扩展性", "score": 85.7},
      {"label": "维护性", "score": 90.1},
      {"label": "用户体验", "score": 87.3}
    ],    
    "radar_option": {
      "title": {"text": "系统性能雷达图", "subtext": "六大维度综合评估"},
      "polar": [{
        "indicator": [
          {"text": "可用性", "max": 100},
          {"text": "性能", "max": 100},
          {"text": "安全性", "max": 100},
          {"text": "可扩展性", "max": 100},
          {"text": "维护性", "max": 100},
          {"text": "用户体验", "max": 100}
        ],
        "radius": 120
      }],
      "series": [{
        "name": "当前系统",
        "type": "radar",
        "data": [{"value": [95.5, 88.2, 92.8, 85.7, 90.1, 87.3], "name": "当前状态"}]
      }, {
        "name": "目标系统",
        "type": "radar", 
        "data": [{"value": [98, 95, 96, 92, 94, 93], "name": "目标状态"}]
      }]
    },
    "chord_option": {
      "title": {"text": "微服务架构关系图", "subtext": "服务间依赖与通信关系"},
      "nodes": [
        {"id": "API网关", "name": "API网关", "category": 0, "symbolSize": 60},
        {"id": "用户服务", "name": "用户服务", "category": 1, "symbolSize": 50},
        {"id": "订单服务", "name": "订单服务", "category": 1, "symbolSize": 55},
        {"id": "支付服务", "name": "支付服务", "category": 1, "symbolSize": 45},
        {"id": "商品服务", "name": "商品服务", "category": 1, "symbolSize": 50},
        {"id": "库存服务", "name": "库存服务", "category": 2, "symbolSize": 45},
        {"id": "物流服务", "name": "物流服务", "category": 2, "symbolSize": 40},
        {"id": "通知服务", "name": "通知服务", "category": 3, "symbolSize": 35},
        {"id": "日志服务", "name": "日志服务", "category": 3, "symbolSize": 30},
        {"id": "监控服务", "name": "监控服务", "category": 3, "symbolSize": 35},
        {"id": "配置中心", "name": "配置中心", "category": 4, "symbolSize": 40},
        {"id": "注册中心", "name": "注册中心", "category": 4, "symbolSize": 45},
        {"id": "数据库集群", "name": "数据库集群", "category": 5, "symbolSize": 55},
        {"id": "缓存集群", "name": "缓存集群", "category": 5, "symbolSize": 50},
        {"id": "消息队列", "name": "消息队列", "category": 5, "symbolSize": 45}
      ],
      "links": [
        {"source": "API网关", "target": "用户服务", "value": 35},
        {"source": "API网关", "target": "订单服务", "value": 40},
        {"source": "API网关", "target": "支付服务", "value": 30},
        {"source": "API网关", "target": "商品服务", "value": 25},
        {"source": "用户服务", "target": "订单服务", "value": 20},
        {"source": "用户服务", "target": "支付服务", "value": 15},
        {"source": "订单服务", "target": "支付服务", "value": 25},
        {"source": "订单服务", "target": "商品服务", "value": 18},
        {"source": "订单服务", "target": "库存服务", "value": 22},
        {"source": "商品服务", "target": "库存服务", "value": 20},
        {"source": "订单服务", "target": "物流服务", "value": 15},
        {"source": "支付服务", "target": "通知服务", "value": 12},
        {"source": "订单服务", "target": "通知服务", "value": 10},
        {"source": "物流服务", "target": "通知服务", "value": 8},
        {"source": "用户服务", "target": "日志服务", "value": 8},
        {"source": "订单服务", "target": "日志服务", "value": 10},
        {"source": "支付服务", "target": "日志服务", "value": 8},
        {"source": "商品服务", "target": "日志服务", "value": 6},
        {"source": "库存服务", "target": "日志服务", "value": 5},
        {"source": "物流服务", "target": "日志服务", "value": 4},
        {"source": "通知服务", "target": "日志服务", "value": 3},
        {"source": "API网关", "target": "监控服务", "value": 15},
        {"source": "用户服务", "target": "监控服务", "value": 12},
        {"source": "订单服务", "target": "监控服务", "value": 15},
        {"source": "支付服务", "target": "监控服务", "value": 10},
        {"source": "商品服务", "target": "监控服务", "value": 8},
        {"source": "库存服务", "target": "监控服务", "value": 6},
        {"source": "物流服务", "target": "监控服务", "value": 5},
        {"source": "通知服务", "target": "监控服务", "value": 4},
        {"source": "用户服务", "target": "配置中心", "value": 8},
        {"source": "订单服务", "target": "配置中心", "value": 10},
        {"source": "支付服务", "target": "配置中心", "value": 8},
        {"source": "商品服务", "target": "配置中心", "value": 6},
        {"source": "库存服务", "target": "配置中心", "value": 5},
        {"source": "物流服务", "target": "配置中心", "value": 4},
        {"source": "通知服务", "target": "配置中心", "value": 3},
        {"source": "用户服务", "target": "注册中心", "value": 12},
        {"source": "订单服务", "target": "注册中心", "value": 15},
        {"source": "支付服务", "target": "注册中心", "value": 12},
        {"source": "商品服务", "target": "注册中心", "value": 10},
        {"source": "库存服务", "target": "注册中心", "value": 8},
        {"source": "物流服务", "target": "注册中心", "value": 6},
        {"source": "通知服务", "target": "注册中心", "value": 4},
        {"source": "用户服务", "target": "数据库集群", "value": 25},
        {"source": "订单服务", "target": "数据库集群", "value": 30},
        {"source": "支付服务", "target": "数据库集群", "value": 20},
        {"source": "商品服务", "target": "数据库集群", "value": 18},
        {"source": "库存服务", "target": "数据库集群", "value": 22},
        {"source": "物流服务", "target": "数据库集群", "value": 15},
        {"source": "用户服务", "target": "缓存集群", "value": 20},
        {"source": "订单服务", "target": "缓存集群", "value": 25},
        {"source": "商品服务", "target": "缓存集群", "value": 15},
        {"source": "库存服务", "target": "缓存集群", "value": 18},
        {"source": "支付服务", "target": "消息队列", "value": 12},
        {"source": "订单服务", "target": "消息队列", "value": 15},
        {"source": "库存服务", "target": "消息队列", "value": 10},
        {"source": "物流服务", "target": "消息队列", "value": 8},
        {"source": "通知服务", "target": "消息队列", "value": 6}
      ],
      "categories": [
        {"name": "网关层", "itemStyle": {"color": "#ff6b6b"}},
        {"name": "业务服务", "itemStyle": {"color": "#4ecdc4"}},
        {"name": "支撑服务", "itemStyle": {"color": "#45b7d1"}},
        {"name": "运维服务", "itemStyle": {"color": "#96ceb4"}},
        {"name": "基础设施", "itemStyle": {"color": "#feca57"}},
        {"name": "数据存储", "itemStyle": {"color": "#ff9ff3"}}
      ]
    }
  }'
```

## 功能特性

- ✅ 格式化文本（标题、副标题、正文）
- ✅ 数据表格（带样式）
- ✅ 图片支持（远程 URL、本地文件、base64）
- ✅ 雷达图（基于 pyecharts）
- ✅ 和弦关系图（基于 pyecharts Graph）
- ✅ 中文显示支持
- ✅ HTTP API 接口

## 环境要求
- Python 3.10+
- Linux/macOS/Windows

## 本地开发环境安装

### macOS/Linux
```bash
# 克隆项目
git clone <your-repo-url>
cd pdf_gen

# 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 安装 playwright 浏览器内核
playwright install chromium

# 核心：启动服务
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload

# 核心：测试项目


### Windows
```bash
# 克隆项目
git clone <your-repo-url>
cd pdf_gen

# 创建虚拟环境
python -m venv .venv
.venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 安装 playwright 浏览器内核
playwright install chromium

# 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

## Linux 服务器部署

### 1. 系统环境准备
```bash
# 更新系统包
sudo apt update && sudo apt upgrade -y

# 安装 Python 3.10+ 和 pip
sudo apt install python3 python3-pip python3-venv -y

# 安装系统依赖（用于 playwright）
sudo apt install -y \
    libnss3 \
    libatk-bridge2.0-0 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libxss1 \
    libasound2 \
    libatspi2.0-0 \
    libgtk-3-0 \
    libgdk-pixbuf2.0-0

# 安装 nginx（可选，用于反向代理）
sudo apt install nginx -y
```

### 2. 项目部署
```bash
# 创建项目目录
sudo mkdir -p /opt/pdf_gen
sudo chown $USER:$USER /opt/pdf_gen
cd /opt/pdf_gen

# 克隆项目（替换为你的仓库地址）
git clone <your-repo-url> .

# 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 安装 playwright 浏览器内核
playwright install chromium
```

### 3. 创建系统服务
```bash
# 创建服务文件
sudo tee /etc/systemd/system/pdf-gen.service > /dev/null <<EOF
[Unit]
Description=PDF Generator API
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=/opt/pdf_gen
Environment=PATH=/opt/pdf_gen/.venv/bin
ExecStart=/opt/pdf_gen/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# 重新加载 systemd
sudo systemctl daemon-reload

# 启用并启动服务
sudo systemctl enable pdf-gen
sudo systemctl start pdf-gen

# 检查服务状态
sudo systemctl status pdf-gen
```

### 4. Nginx 配置（可选）
```bash
# 创建 nginx 配置
sudo tee /etc/nginx/sites-available/pdf-gen > /dev/null <<EOF
server {
    listen 80;
    server_name your-domain.com;  # 替换为你的域名

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location /static/ {
        alias /opt/pdf_gen/static/;
        expires 1h;
        add_header Cache-Control "public, immutable";
    }
}
EOF

# 启用站点
sudo ln -s /etc/nginx/sites-available/pdf-gen /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 5. 防火墙配置
```bash
# 如果使用 ufw
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 8080/tcp  # 如果直接访问

# 如果使用 iptables
sudo iptables -A INPUT -p tcp --dport 80 -j ACCEPT
sudo iptables -A INPUT -p tcp --dport 443 -j ACCEPT
sudo iptables -A INPUT -p tcp --dport 8080 -j ACCEPT
```

## API 接口说明

### 基础接口
- `GET /` - 服务状态
- `POST /generate` - 生成 PDF
- `GET /download/{filename}` - 下载 PDF

### 完整示例

#### 健康检测
curl -f http://localhost:8080 # 无问题
curl -f http://devbox-python-api-test.ns-0tw4td5v.svc.cluster.local:8080 # 服务期间的交互需要内网访问，无问题

模型返回：
{"download_url":"http://localhost:8080/download/report_97bd3c937ad7.pdf","filename":"report_97bd3c937ad7.pdf"}

本地下载：
https://ibdfimaidalm.jla.petrotech.cnpc/download/report_97bd3c937ad7.pdf # 电脑web访问，需要公网访问

#### 1. 基础 PDF 生成
```bash
curl -X POST http://localhost:8080/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "示例报告",
    "name": "张三",
    "subtitle": "本报告为演示用途",
    "image_url": "https://picsum.photos/800/400",
    "scores": [
      {"label": "语文", "score": 92.5},
      {"label": "数学", "score": 88.0},
      {"label": "英语", "score": 95.0}
    ]
  }'
```

#### 2. 包含雷达图的完整示例
```bash
curl -X POST http://localhost:8080/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "含雷达图与图片示例",
    "name": "演示",
    "subtitle": "pyecharts 雷达图 + 远程图片",
    "image_url": "https://picsum.photos/800/400",
    "scores": [{"label": "示例", "score": 100}],
    "radar_option": {
      "title": {"text": "罗纳尔多 vs 舍普琴科", "subtext": "完全实况球员数据"},
      "tooltip": {"trigger": "axis"},
      "legend": {"x": "center", "data": ["罗纳尔多", "舍普琴科"]},
      "toolbox": {"show": true, "feature": {"mark": {"show": true}, "dataView": {"show": true, "readOnly": false}, "restore": {"show": true}, "saveAsImage": {"show": true}}},
      "calculable": true,
      "polar": [{
        "indicator": [
          {"text": "进攻", "max": 100},
          {"text": "防守", "max": 100},
          {"text": "体能", "max": 100},
          {"text": "速度", "max": 100},
          {"text": "力量", "max": 100},
          {"text": "技巧", "max": 100}
        ],
        "radius": 130
      }],
      "series": [{
        "name": "完全实况球员数据",
        "type": "radar",
        "itemStyle": {"normal": {"areaStyle": {"type": "default"}}},
        "data": [
          {"value": [97,42,88,94,90,86], "name": "舍普琴科"},
          {"value": [97,32,74,95,88,92], "name": "罗纳尔多"}
        ]
      }]
    }
  }'
```

#### 3. 包含和弦关系图的示例
```bash
curl -X POST http://localhost:8080/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "含和弦关系图示例",
    "name": "演示",
    "subtitle": "pyecharts 和弦关系图功能",
    "scores": [{"label": "关系图", "score": 100}],
    "chord_option": {
      "title": {"text": "测试和弦关系图", "subtext": "功能验证"},
      "nodes": [
        {"id": "A", "name": "节点A", "category": 0},
        {"id": "B", "name": "节点B", "category": 1},
        {"id": "C", "name": "节点C", "category": 2},
        {"id": "D", "name": "节点D", "category": 0}
      ],
      "links": [
        {"source": "A", "target": "B", "value": 10},
        {"source": "B", "target": "C", "value": 15},
        {"source": "C", "target": "D", "value": 8},
        {"source": "D", "target": "A", "value": 12}
      ],
      "categories": [
        {"name": "类别1"},
        {"name": "类别2"},
        {"name": "类别3"}
      ]
    }
  }'
```

#### 4. 完整功能示例（雷达图+和弦图+图片）

去除 "image_url": "https://picsum.photos/400/300",

```bash
curl -X POST http://localhost:8080/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "完整功能测试报告",
    "name": "完整测试",
    "subtitle": "雷达图+和弦图+图片功能验证",    
    "scores": [
      {"label": "雷达图", "score": 95},
      {"label": "和弦图", "score": 90},
      {"label": "图片", "score": 100}
    ],
    "radar_option": {
      "title": {"text": "测试雷达图", "subtext": "功能验证"},
      "polar": [{
        "indicator": [
          {"text": "功能A", "max": 100},
          {"text": "功能B", "max": 100},
          {"text": "功能C", "max": 100}
        ],
        "radius": 130
      }],
      "series": [{
        "name": "测试数据",
        "type": "radar",
        "data": [{"value": [85,90,75], "name": "测试系列"}]
      }]
    },
    "chord_option": {
      "title": {"text": "测试和弦关系图", "subtext": "功能验证"},
      "nodes": [
        {"id": "A", "name": "节点A", "category": 0},
        {"id": "B", "name": "节点B", "category": 1},
        {"id": "C", "name": "节点C", "category": 2}
      ],
      "links": [
        {"source": "A", "target": "B", "value": 10},
        {"source": "B", "target": "C", "value": 15},
        {"source": "C", "target": "A", "value": 8}
      ],
      "categories": [
        {"name": "类别1"},
        {"name": "类别2"},
        {"name": "类别3"}
      ]
    }
  }'
```

下载地址：
https://ibdfimaidalm.jla.petrotech.cnpc/download/report_17d3bdabf285.pdf 
（当前出现playwright相关报错）

### 响应格式
```json
{
  "download_url": "http://localhost:8080/download/report_xxx.pdf",
  "filename": "report_xxx.pdf"
}
```

### 综合测试格式

```
cd /Users/king/File/code_project/11_project_ec_2025_llm/pdf_gen && echo "4️⃣ 测试完整功能（雷达图+和弦图+图片）..." && curl -s -X POST http://localhost:8080/generate -H "Content-Type: application/json" -d '{"title":"完整功能测试报告","name":"完整测试","subtitle":"雷达图+和弦图+图片功能验证","image_url":"https://picsum.photos/400/300","scores":[{"label":"雷达图", "score": 95}, {"label":"和弦图", "score": 90}, {"label":"图片", "score": 100}],"radar_option":{"title":{"text":"测试雷达图","subtext":"功能验证"},"polar":[{"indicator":[{"text":"功能A","max":100},{"text":"功能B","max":100},{"text":"功能C","max":100}],"radius":130}],"series":[{"name":"测试数据","type":"radar","data":[{"value":[85,90,75],"name":"测试系列"}]}]},"chord_option":{"title":{"text":"测试和弦关系图","subtext":"功能验证"},"nodes":[{"id":"A","name":"节点A","category":0},{"id":"B","name":"节点B","category":1},{"id":"C","name":"节点C","category":2}],"links":[{"source":"A","target":"B","value":10},{"source":"B","target":"C","value":15},{"source":"C","target":"A","value":8}],"categories":[{"name":"类别1"},{"name":"类别2"},{"name":"类别3"}]}}' | cat
```

## 配置说明

### 请求参数
- `title`: PDF 标题
- `name`: 用户姓名（可选）
- `subtitle`: 副标题（可选）
- `image_url`: 图片地址（支持 http/https、file://、data:image/...、本地相对路径）
- `scores`: 分数列表
- `radar_option`: 雷达图配置（可选，支持完整的 ECharts 配置格式）
- `chord_option`: 和弦关系图配置（可选，包含 nodes、links、categories）

### 图片支持
- **远程图片**: `https://example.com/image.jpg`
- **本地文件**: `image.jpg`（相对于项目根目录）
- **绝对路径**: `/path/to/image.jpg`
- **file:// 协议**: `file:///path/to/image.jpg`
- **base64**: `data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...`

### 雷达图配置
支持完整的 ECharts 雷达图配置，包括：
- 标题和副标题
- 图例配置
- 工具箱功能
- 数据系列
- 样式配置

### 和弦关系图配置
支持 pyecharts Graph 图表配置，包含以下字段：
- **title**: 图表标题配置
  - `text`: 主标题
  - `subtext`: 副标题（可选）
- **nodes**: 节点数组
  - `id`: 节点唯一标识
  - `name`: 节点显示名称
  - `category`: 节点类别索引
- **links**: 连接数组
  - `source`: 源节点 ID
  - `target`: 目标节点 ID
  - `value`: 连接权重值
- **categories**: 类别数组
  - `name`: 类别名称

## 生产环境建议

### 安全配置
- 添加 API 认证（JWT、API Key 等）
- 配置 HTTPS
- 设置请求频率限制
- 文件清理策略

### 性能优化
- 使用 Redis 缓存
- 配置 CDN 加速
- 数据库存储文件元信息
- 异步任务处理

### 监控日志
- 配置日志轮转
- 监控服务状态
- 错误告警机制
- 性能指标收集

## 故障排除

### 常见问题
1. **中文显示为方块**: 确保系统安装了中文字体
2. **图片无法加载**: 检查网络连接和图片 URL 有效性
3. **雷达图生成失败**: 确认 playwright 浏览器内核已安装
4. **服务启动失败**: 检查端口占用和权限设置

### 日志查看
```bash
# 查看服务日志
sudo journalctl -u pdf-gen -f

# 查看 nginx 日志
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

## 开发说明

- 生成的文件保存在 `static/` 目录
- 支持热重载开发模式
- 可通过环境变量配置参数
- 支持自定义样式和模板

## 代码加密与保护

### 方案1：PyArmor 加密（推荐）

#### 安装 PyArmor
```bash
# 安装 PyArmor
pip install pyarmor

# 或者使用国内镜像
pip install pyarmor -i https://pypi.tuna.tsinghua.edu.cn/simple/
```

#### 加密整个项目
```bash
# 创建加密脚本
cat > encrypt_project.sh << 'EOF'
#!/bin/bash

echo "开始加密 PDF 生成器项目..."

# 创建加密后的目录
mkdir -p encrypted_app

# 使用 PyArmor 加密整个 app 目录
pyarmor obfuscate --recursive \
    --output encrypted_app \
    --exclude __pycache__ \
    --exclude *.pyc \
    app/

# 复制必要的非 Python 文件
cp -r static encrypted_app/ 2>/dev/null || mkdir -p encrypted_app/static
cp requirements.txt encrypted_app/ 2>/dev/null || echo "# 依赖已包含在加密包中" > encrypted_app/requirements.txt

# 创建启动脚本
cat > encrypted_app/start.py << 'PYTHON_EOF'
#!/usr/bin/env python3
"""
加密后的 PDF 生成器启动脚本
"""
import os
import sys
import uvicorn

# 添加加密后的模块路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    """启动加密后的服务"""
    try:
        # 导入加密后的模块
        from app.main import app
        
        print("🚀 启动加密后的 PDF 生成器服务...")
        print("📁 静态文件目录: static/")
        print("🌐 服务地址: http://0.0.0.0:8080")
        print("📖 API 文档: http://0.0.0.0:8080/docs")
        
        # 启动服务
        uvicorn.run(
            "app.main:app",
            host="0.0.0.0",
            port=8080,
            reload=False,  # 生产环境关闭热重载
            log_level="info"
        )
    except ImportError as e:
        print(f"❌ 导入加密模块失败: {e}")
        print("请确保已正确安装所有依赖")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 启动服务失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
PYTHON_EOF

chmod +x encrypted_app/start.py

# 创建部署脚本
cat > encrypted_app/deploy.sh << 'EOF'
#!/bin/bash
# 加密版本部署脚本

echo "部署加密后的 PDF 生成器..."

# 安装依赖
pip install -r requirements.txt

# 创建静态目录
mkdir -p static

# 启动服务
python start.py
EOF

chmod +x encrypted_app/deploy.sh

echo "✅ 项目加密完成！"
echo "📁 加密后的文件在: encrypted_app/"
echo "🚀 启动命令: cd encrypted_app && python start.py"
echo "📦 部署命令: cd encrypted_app && ./deploy.sh"
EOF

chmod +x encrypt_project.sh
./encrypt_project.sh
```

#### 高级加密配置
```bash
# 创建高级加密配置文件
cat > pyarmor_config.py << 'EOF'
# PyArmor 高级配置
config = {
    # 加密模式
    'mode': 'advanced',  # basic, advanced, super
    
    # 许可证配置
    'license': {
        'expired_date': '2025-12-31',  # 过期时间
        'bind_machine': True,          # 绑定机器
        'bind_domain': 'your-domain.com',  # 绑定域名
    },
    
    # 混淆配置
    'obfuscate': {
        'wrap_mode': 1,      # 包装模式
        'restrict_mode': 1,  # 限制模式
        'advanced_mode': 2,  # 高级模式
    },
    
    # 输出配置
    'output': {
        'recursive': True,   # 递归处理
        'exclude': ['__pycache__', '*.pyc', 'tests', 'docs'],
    }
}
EOF

# 使用高级配置加密
pyarmor obfuscate --config pyarmor_config.py \
    --output encrypted_app_advanced \
    app/
```

### 方案2：Cython 编译

#### 安装 Cython
```bash
pip install cython
```

#### 创建编译脚本
```bash
# 创建 setup.py
cat > setup.py << 'EOF'
from setuptools import setup, Extension
from Cython.Build import cythonize
import os

# 获取所有 Python 文件
def get_py_files(directory):
    py_files = []
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith('.py'):
                py_files.append(os.path.join(root, file))
    return py_files

# 编译配置
extensions = []
for py_file in get_py_files('app'):
    if not py_file.endswith('__init__.py'):
        module_name = py_file.replace('/', '.').replace('.py', '')
        extensions.append(Extension(module_name, [py_file]))

setup(
    name="pdf_gen_cython",
    version="1.0.0",
    ext_modules=cythonize(extensions, compiler_directives={
        'language_level': 3,
        'embedsignature': True,
    }),
    zip_safe=False,
)
EOF

# 编译项目
python setup.py build_ext --inplace
```

### 方案3：Docker 容器化保护

#### 创建安全 Dockerfile
```bash
cat > Dockerfile.secure << 'EOF'
# 多阶段构建的安全 Dockerfile
FROM python:3.10-slim as builder

# 安装构建依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# 安装 PyArmor
RUN pip install pyarmor

# 复制源代码
COPY app/ /tmp/app/
COPY requirements.txt /tmp/

# 加密源代码
RUN pyarmor obfuscate --recursive \
    --output /tmp/encrypted_app \
    /tmp/app/

# 生产镜像
FROM python:3.10-slim

# 安装运行时依赖
RUN apt-get update && apt-get install -y \
    libnss3 \
    libatk-bridge2.0-0 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libxss1 \
    libasound2 \
    libatspi2.0-0 \
    libgtk-3-0 \
    libgdk-pixbuf2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 复制加密后的代码
COPY --from=builder /tmp/encrypted_app/ ./app/
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 安装 playwright
RUN playwright install chromium --with-deps

# 创建非 root 用户
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# 创建静态目录
RUN mkdir -p static

# 暴露端口
EXPOSE 8080

# 健康检查
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/ || exit 1

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
EOF

# 构建安全镜像
docker build -f Dockerfile.secure -t pdf-gen-secure .
```

### 方案4：环境变量保护

#### 创建配置管理脚本
```bash
cat > config_manager.py << 'EOF'
#!/usr/bin/env python3
"""
配置管理器 - 通过环境变量保护敏感配置
"""
import os
import base64
import hashlib
from typing import Optional

class ConfigManager:
    def __init__(self):
        self._config_cache = {}
    
    def get_secret(self, key: str, default: str = "") -> str:
        """获取加密的配置项"""
        env_key = f"PDF_GEN_{key.upper()}"
        value = os.getenv(env_key, default)
        
        if value.startswith("ENC:"):
            # 解密环境变量
            return self._decrypt_value(value[4:])
        return value
    
    def _decrypt_value(self, encrypted_value: str) -> str:
        """解密配置值"""
        try:
            # 简单的 base64 解密（生产环境应使用更强的加密）
            decoded = base64.b64decode(encrypted_value.encode()).decode()
            return decoded
        except Exception:
            return ""
    
    def _encrypt_value(self, value: str) -> str:
        """加密配置值"""
        return base64.b64encode(value.encode()).decode()
    
    def set_secret(self, key: str, value: str, encrypt: bool = True):
        """设置配置项"""
        env_key = f"PDF_GEN_{key.upper()}"
        if encrypt:
            encrypted = self._encrypt_value(value)
            os.environ[env_key] = f"ENC:{encrypted}"
        else:
            os.environ[env_key] = value

# 全局配置管理器实例
config = ConfigManager()

# 预定义配置项
REQUIRED_CONFIGS = [
    "API_KEY",
    "SECRET_KEY", 
    "DATABASE_URL",
    "REDIS_URL",
    "LOG_LEVEL"
]

def validate_config():
    """验证配置完整性"""
    missing = []
    for config_name in REQUIRED_CONFIGS:
        if not config.get_secret(config_name.lower()):
            missing.append(config_name)
    
    if missing:
        raise ValueError(f"缺少必要的配置项: {', '.join(missing)}")
    
    return True

if __name__ == "__main__":
    # 设置示例配置
    config.set_secret("api_key", "your-secret-api-key-here")
    config.set_secret("secret_key", "your-secret-key-for-signing")
    
    print("配置已设置，请将以下环境变量添加到系统中:")
    for key in ["API_KEY", "SECRET_KEY"]:
        env_key = f"PDF_GEN_{key}"
        value = os.getenv(env_key, "")
        print(f"export {env_key}='{value}'")
EOF
```

### 方案5：许可证验证系统

#### 创建许可证管理器
```bash
cat > license_manager.py << 'EOF'
#!/usr/bin/env python3
"""
许可证管理器 - 验证软件许可证
"""
import os
import json
import hashlib
import time
from datetime import datetime, timedelta
from typing import Dict, Optional

class LicenseManager:
    def __init__(self, license_file: str = "license.json"):
        self.license_file = license_file
        self._license_data = None
    
    def generate_license(self, 
                        customer_name: str,
                        expiry_date: str,
                        features: list = None,
                        machine_id: str = None) -> Dict:
        """生成许可证"""
        license_data = {
            "customer_name": customer_name,
            "expiry_date": expiry_date,
            "features": features or ["pdf_generation", "radar_chart"],
            "machine_id": machine_id or self._get_machine_id(),
            "issued_date": datetime.now().isoformat(),
            "version": "1.0.0"
        }
        
        # 生成许可证签名
        license_data["signature"] = self._generate_signature(license_data)
        
        return license_data
    
    def validate_license(self) -> bool:
        """验证许可证"""
        try:
            if not os.path.exists(self.license_file):
                print("❌ 许可证文件不存在")
                return False
            
            with open(self.license_file, 'r') as f:
                license_data = json.load(f)
            
            # 验证签名
            if not self._verify_signature(license_data):
                print("❌ 许可证签名无效")
                return False
            
            # 验证过期时间
            expiry_date = datetime.fromisoformat(license_data["expiry_date"])
            if datetime.now() > expiry_date:
                print("❌ 许可证已过期")
                return False
            
            # 验证机器ID
            if license_data.get("machine_id"):
                current_machine_id = self._get_machine_id()
                if current_machine_id != license_data["machine_id"]:
                    print("❌ 许可证与当前机器不匹配")
                    return False
            
            print("✅ 许可证验证通过")
            return True
            
        except Exception as e:
            print(f"❌ 许可证验证失败: {e}")
            return False
    
    def _get_machine_id(self) -> str:
        """获取机器唯一标识"""
        # 简单的机器ID生成（生产环境应使用更复杂的方法）
        machine_info = [
            os.getenv("HOSTNAME", ""),
            os.getenv("USER", ""),
            str(os.getpid())
        ]
        return hashlib.md5("".join(machine_info).encode()).hexdigest()
    
    def _generate_signature(self, data: Dict) -> str:
        """生成许可证签名"""
        # 移除现有签名
        data_copy = data.copy()
        data_copy.pop("signature", None)
        
        # 生成签名
        content = json.dumps(data_copy, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()
    
    def _verify_signature(self, data: Dict) -> bool:
        """验证许可证签名"""
        signature = data.get("signature")
        if not signature:
            return False
        
        # 重新生成签名进行对比
        expected_signature = self._generate_signature(data)
        return signature == expected_signature

# 全局许可证管理器
license_manager = LicenseManager()

def require_license(func):
    """装饰器：要求有效的许可证"""
    def wrapper(*args, **kwargs):
        if not license_manager.validate_license():
            raise RuntimeError("需要有效的许可证才能使用此功能")
        return func(*args, **kwargs)
    return wrapper

if __name__ == "__main__":
    # 生成示例许可证
    license_data = license_manager.generate_license(
        customer_name="测试客户",
        expiry_date=(datetime.now() + timedelta(days=365)).isoformat(),
        features=["pdf_generation", "radar_chart", "image_support"]
    )
    
    # 保存许可证
    with open("license.json", 'w') as f:
        json.dump(license_data, f, indent=2)
    
    print("✅ 示例许可证已生成: license.json")
EOF
```

### 方案6：启动脚本保护

#### 创建受保护的启动脚本
```bash
cat > secure_start.py << 'EOF'
#!/usr/bin/env python3
"""
受保护的启动脚本
"""
import os
import sys
import time
import hashlib
from datetime import datetime

def check_environment():
    """检查运行环境"""
    required_vars = [
        "PDF_GEN_API_KEY",
        "PDF_GEN_SECRET_KEY"
    ]
    
    missing = []
    for var in required_vars:
        if not os.getenv(var):
            missing.append(var)
    
    if missing:
        print(f"❌ 缺少必要的环境变量: {', '.join(missing)}")
        return False
    
    return True

def verify_integrity():
    """验证代码完整性"""
    try:
        # 检查关键文件是否存在
        critical_files = [
            "app/main.py",
            "app/pdf_generator.py",
            "app/models.py"
        ]
        
        for file_path in critical_files:
            if not os.path.exists(file_path):
                print(f"❌ 关键文件缺失: {file_path}")
                return False
        
        # 简单的文件完整性检查
        with open("app/main.py", 'rb') as f:
            content = f.read()
            file_hash = hashlib.sha256(content).hexdigest()
            
        # 这里可以添加预计算的哈希值进行对比
        # expected_hash = "your-precomputed-hash"
        # if file_hash != expected_hash:
        #     print("❌ 文件完整性验证失败")
        #     return False
        
        return True
        
    except Exception as e:
        print(f"❌ 完整性验证失败: {e}")
        return False

def main():
    """主启动函数"""
    print("🔒 启动受保护的 PDF 生成器服务...")
    
    # 环境检查
    if not check_environment():
        sys.exit(1)
    
    # 完整性验证
    if not verify_integrity():
        sys.exit(1)
    
    # 许可证验证
    try:
        from license_manager import license_manager
        if not license_manager.validate_license():
            print("❌ 许可证验证失败")
            sys.exit(1)
    except ImportError:
        print("⚠️  许可证管理器未找到，跳过许可证验证")
    
    # 启动服务
    try:
        import uvicorn
        from app.main import app
        
        print("✅ 所有检查通过，启动服务...")
        print(f"🕐 启动时间: {datetime.now()}")
        print("🌐 服务地址: http://0.0.0.0:8080")
        
        uvicorn.run(
            "app.main:app",
            host="0.0.0.0",
            port=8080,
            reload=False,
            log_level="info"
        )
        
    except Exception as e:
        print(f"❌ 启动服务失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
EOF
```

## 部署加密版本

### 创建部署脚本
```bash
cat > deploy_encrypted.sh << 'EOF'
#!/bin/bash
# 加密版本部署脚本

echo "🚀 部署加密后的 PDF 生成器..."

# 检查是否已加密
if [ ! -d "encrypted_app" ]; then
    echo "❌ 未找到加密后的应用，请先运行加密脚本"
    exit 1
fi

# 进入加密目录
cd encrypted_app

# 设置环境变量
export PDF_GEN_API_KEY="your-api-key-here"
export PDF_GEN_SECRET_KEY="your-secret-key-here"
export PDF_GEN_LOG_LEVEL="info"

# 安装依赖
pip install -r requirements.txt

# 安装 playwright
playwright install chromium --with-deps

# 创建静态目录
mkdir -p static

# 启动加密服务
python start.py
EOF

chmod +x deploy_encrypted.sh
```

## 安全建议

### 1. 多层保护
- 使用 PyArmor 加密源代码
- 添加许可证验证
- 环境变量保护敏感配置
- 容器化部署

### 2. 运行时保护
- 定期检查许可证有效性
- 监控异常访问
- 日志审计
- 自动过期处理

### 3. 分发保护
- 使用 Docker 镜像分发
- 加密配置文件
- 签名验证
- 版本控制

### 4. 生产环境
- 使用 HTTPS
- API 密钥认证
- 请求频率限制
- 文件访问控制

选择适合你安全需求的方案组合使用，建议至少使用 PyArmor 加密 + 许可证验证的组合。
