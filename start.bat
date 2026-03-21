@echo off
echo ========================================
echo 中文食谱知识问答系统 - 启动脚本
echo ========================================
echo.

echo 检查Python环境...
python --version
if errorlevel 1 (
    echo 错误: 未找到Python，请先安装Python 3.8+
    pause
    exit /b 1
)

echo.
echo 检查依赖...
pip show fastapi >nul 2>&1
if errorlevel 1 (
    echo 正在安装依赖...
    pip install -r requirements.txt
)

echo.
echo 创建必要的目录...
if not exist "cache" mkdir cache
if not exist "uploads" mkdir uploads
if not exist "static" mkdir static

echo.
echo 启动服务器...
echo 服务地址: http://localhost:8000
echo API文档: http://localhost:8000/docs
echo.
python main.py

pause
