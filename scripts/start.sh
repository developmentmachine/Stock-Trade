#!/bin/bash

# 量化交易系统启动脚本
# 用于快速启动开发环境

set -e

echo "🚀 启动量化交易系统..."

# 检查必要的工具
check_requirements() {
    echo "📋 检查系统要求..."
    
    if ! command -v docker &> /dev/null; then
        echo "❌ Docker 未安装，请先安装 Docker"
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        echo "❌ Docker Compose 未安装，请先安装 Docker Compose"
        exit 1
    fi
    
    echo "✅ 系统要求检查通过"
}

# 创建环境变量文件
setup_env() {
    if [ ! -f .env ]; then
        echo "📝 创建环境变量文件..."
        cp .env.example .env
        echo "✅ 已创建 .env 文件，请根据需要修改配置"
    else
        echo "✅ 环境变量文件已存在"
    fi
}

# 启动数据库服务
start_databases() {
    echo "🗄️  启动数据库服务..."
    docker-compose up -d postgres redis influxdb
    
    echo "⏳ 等待数据库服务启动..."
    sleep 10
    
    # 检查数据库连接
    echo "🔍 检查数据库连接..."
    docker-compose exec -T postgres pg_isready -U quant_user -d quant_trading || {
        echo "❌ PostgreSQL 连接失败"
        exit 1
    }
    
    docker-compose exec -T redis redis-cli ping || {
        echo "❌ Redis 连接失败"
        exit 1
    }
    
    echo "✅ 数据库服务启动成功"
}

# 启动后端服务
start_backend() {
    echo "🔧 启动后端服务..."
    docker-compose up -d backend
    
    echo "⏳ 等待后端服务启动..."
    sleep 15
    
    # 检查后端健康状态
    echo "🔍 检查后端服务状态..."
    for i in {1..30}; do
        if curl -f http://localhost:8000/health > /dev/null 2>&1; then
            echo "✅ 后端服务启动成功"
            break
        fi
        
        if [ $i -eq 30 ]; then
            echo "❌ 后端服务启动超时"
            docker-compose logs backend
            exit 1
        fi
        
        echo "⏳ 等待后端服务启动... ($i/30)"
        sleep 2
    done
}

# 启动前端服务（可选）
start_frontend() {
    if [ "$1" = "--with-frontend" ]; then
        echo "🎨 启动前端服务..."
        docker-compose up -d frontend
        echo "✅ 前端服务启动成功"
    fi
}

# 显示服务信息
show_info() {
    echo ""
    echo "🎉 量化交易系统启动完成！"
    echo ""
    echo "📊 服务地址："
    echo "  - API文档:     http://localhost:8000/docs"
    echo "  - API管理:     http://localhost:8000/redoc"
    echo "  - 健康检查:    http://localhost:8000/health"
    
    if [ "$1" = "--with-frontend" ]; then
        echo "  - 前端应用:    http://localhost:3000"
    fi
    
    echo ""
    echo "🗄️  数据库连接："
    echo "  - PostgreSQL:  localhost:5432 (quant_user/quant_password)"
    echo "  - Redis:       localhost:6379"
    echo "  - InfluxDB:    localhost:8086"
    echo ""
    echo "📝 常用命令："
    echo "  - 查看日志:    docker-compose logs -f backend"
    echo "  - 停止服务:    docker-compose down"
    echo "  - 重启服务:    docker-compose restart"
    echo ""
    echo "📚 快速测试："
    echo "  curl http://localhost:8000/api/v1/market-data/realtime/AAPL"
    echo ""
}

# 主函数
main() {
    echo "==============================================="
    echo "    量化交易系统 - 开发环境启动脚本"
    echo "==============================================="
    echo ""
    
    check_requirements
    setup_env
    start_databases
    start_backend
    start_frontend "$1"
    show_info "$1"
    
    echo "🚀 系统已就绪，开始您的量化交易之旅！"
}

# 处理命令行参数
case "${1:-}" in
    --help|-h)
        echo "用法: $0 [选项]"
        echo ""
        echo "选项:"
        echo "  --with-frontend    同时启动前端服务"
        echo "  --help, -h         显示此帮助信息"
        echo ""
        exit 0
        ;;
    *)
        main "$1"
        ;;
esac
