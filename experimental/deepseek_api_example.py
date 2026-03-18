#!/usr/bin/env python3
"""
DeepSeek API 调用示例（与官方文档一致的写法）.

使用前请安装: pip install openai
并设置环境变量（注意：是「变量名」DEEPSEEK_API_KEY，key 的值通过 export 传入）:
  export DEEPSEEK_API_KEY="sk-你的密钥"
"""
import os
from openai import OpenAI

# 正确写法：api_key 从「环境变量名」DEEPSEEK_API_KEY 里取，不要写成 environ.get("sk-xxx")
api_key = os.environ.get("DEEPSEEK_API_KEY")
if not api_key:
    raise SystemExit(
        "请先设置环境变量: export DEEPSEEK_API_KEY='sk-你的密钥'"
    )

client = OpenAI(
    api_key=api_key,
    base_url="https://api.deepseek.com",
)

# 非流式（与 AI Scientist 内部调用方式一致）
response = client.chat.completions.create(
    model="deepseek-reasoner",
    messages=[
        {"role": "system", "content": "You are a helpful assistant"},
        {"role": "user", "content": "Hello"},
    ],
    stream=False,
)
print("(非流式) ", response.choices[0].message.content)

# 流式（可选，与你提供的示例一致）
print("(流式) ", end="")
stream = client.chat.completions.create(
    model="deepseek-reasoner",
    messages=[
        {"role": "system", "content": "You are a helpful assistant"},
        {"role": "user", "content": "Say hi in one short sentence."},
    ],
    stream=True,
)
for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
print()
