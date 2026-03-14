curl -f localhost:8080 # 服务期间的交互需要内网访问，无问题

curl -X POST http://127.0.0.1:8080/generate_by_text \
  -H "Content-Type: application/json" \
  -d '{
    "report_text": "这里是完整正文（支持多段与换行）",
    "scores": 110
  }'





