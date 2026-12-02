# TradingAgents-AShare 后端镜像（新服务器 CentOS 7 共存环境专用）
FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ \
    TZ=Asia/Shanghai

WORKDIR /opt/tradingagents

# 主体依赖（httpx 锁 0.25.2 满足 mootdx；google 链已从此文件移除）
COPY requirements.lock.txt /opt/tradingagents/requirements.lock.txt
RUN pip install --no-cache-dir -r /opt/tradingagents/requirements.lock.txt

# google 链（Gemini 备用 provider）用 --no-deps 装：忽略其 httpx>=0.28.1 元数据要求，
# 复刻旧机"httpx 0.25.2 + google-genai 2.7.0 硬塞共存"的状态
RUN pip install --no-cache-dir --no-deps langchain-google-genai==4.2.4 google-genai==2.7.0

CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8088"]
