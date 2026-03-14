#!/bin/bash

# 测试 generate_group_study_report 接口
curl -X POST "http://localhost:8000/generate_group_study_report" \
     -H "Content-Type: application/json" \
     -d '{
       "user_ids": "2c6f0841e492, 26618c8dc128, 88f76b9aa172"
     }'

# 测试 generate_group_study_report 接口 8080
curl -X POST "http://localhost:8080/generate_group_study_report" \
     -H "Content-Type: application/json" \
     -d '{
       "user_ids": "2c6f0841e492, 26618c8dc128, 88f76b9aa172"
     }'
