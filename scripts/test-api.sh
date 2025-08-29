#!/bin/bash

# API测试脚本
# 用于测试量化交易系统的API接口

set -e

BASE_URL="http://localhost:8000"
API_BASE="${BASE_URL}/api/v1"

echo "🧪 开始测试量化交易系统API..."

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 测试函数
test_endpoint() {
    local method=$1
    local endpoint=$2
    local description=$3
    local expected_status=${4:-200}
    
    echo -n "测试 ${description}... "
    
    if [ "$method" = "GET" ]; then
        response=$(curl -s -w "%{http_code}" -o /tmp/response.json "$endpoint")
    else
        response=$(curl -s -w "%{http_code}" -X "$method" -H "Content-Type: application/json" -o /tmp/response.json "$endpoint")
    fi
    
    if [ "$response" = "$expected_status" ]; then
        echo -e "${GREEN}✅ 通过${NC}"
        return 0
    else
        echo -e "${RED}❌ 失败 (状态码: $response)${NC}"
        echo "响应内容:"
        cat /tmp/response.json | jq . 2>/dev/null || cat /tmp/response.json
        echo ""
        return 1
    fi
}

# 检查服务是否运行
echo "🔍 检查服务状态..."
if ! curl -f "$BASE_URL/health" > /dev/null 2>&1; then
    echo -e "${RED}❌ 后端服务未运行，请先启动服务${NC}"
    echo "运行: ./scripts/start.sh"
    exit 1
fi

echo -e "${GREEN}✅ 后端服务正常运行${NC}"
echo ""

# 测试计数器
total_tests=0
passed_tests=0

# 测试健康检查
echo "🏥 测试健康检查API"
total_tests=$((total_tests + 1))
if test_endpoint "GET" "$BASE_URL/health" "健康检查"; then
    passed_tests=$((passed_tests + 1))
fi
echo ""

# 测试数据提供者API
echo "📊 测试数据提供者API"
total_tests=$((total_tests + 1))
if test_endpoint "GET" "$API_BASE/market-data/providers" "数据提供者列表"; then
    passed_tests=$((passed_tests + 1))
fi
echo ""

# 测试实时数据API
echo "⚡ 测试实时数据API"
symbols=("AAPL" "MSFT" "GOOGL" "TSLA")

for symbol in "${symbols[@]}"; do
    total_tests=$((total_tests + 1))
    if test_endpoint "GET" "$API_BASE/market-data/realtime/$symbol" "获取${symbol}实时数据"; then
        passed_tests=$((passed_tests + 1))
    fi
done
echo ""

# 测试历史数据API
echo "📈 测试历史数据API"
end_date=$(date +%Y-%m-%d)
start_date=$(date -d '30 days ago' +%Y-%m-%d)

for symbol in "${symbols[@]:0:2}"; do  # 只测试前两个股票以节省时间
    total_tests=$((total_tests + 1))
    if test_endpoint "GET" "$API_BASE/market-data/historical/$symbol?start_date=$start_date&end_date=$end_date" "获取${symbol}历史数据"; then
        passed_tests=$((passed_tests + 1))
    fi
done
echo ""

# 测试批量数据API
echo "📊 测试批量数据API"
total_tests=$((total_tests + 1))
batch_data='["AAPL", "MSFT"]'
if curl -s -X POST -H "Content-Type: application/json" \
   -d "{\"symbols\": $batch_data, \"start_date\": \"$start_date\", \"end_date\": \"$end_date\"}" \
   "$API_BASE/market-data/batch/historical" > /tmp/batch_response.json; then
    if [ "$(jq 'type' /tmp/batch_response.json 2>/dev/null)" = '"object"' ]; then
        echo -e "测试批量获取历史数据... ${GREEN}✅ 通过${NC}"
        passed_tests=$((passed_tests + 1))
    else
        echo -e "测试批量获取历史数据... ${RED}❌ 失败${NC}"
    fi
else
    echo -e "测试批量获取历史数据... ${RED}❌ 失败${NC}"
fi
echo ""

# 测试数据查询API
echo "🔍 测试数据查询API"
total_tests=$((total_tests + 1))
if test_endpoint "GET" "$API_BASE/market-data/query?symbol=AAPL&limit=10" "数据查询接口"; then
    passed_tests=$((passed_tests + 1))
fi
echo ""

# 测试统计API
echo "📊 测试统计分析API"
total_tests=$((total_tests + 1))
if test_endpoint "GET" "$API_BASE/market-data/stats/AAPL?start_date=$start_date&end_date=$end_date" "统计分析接口"; then
    passed_tests=$((passed_tests + 1))
fi
echo ""

# 性能测试
echo "⚡ 性能测试"
echo "测试API响应时间..."

# 测试实时数据响应时间
start_time=$(date +%s.%N)
curl -s "$API_BASE/market-data/realtime/AAPL" > /dev/null
end_time=$(date +%s.%N)
response_time=$(echo "$end_time - $start_time" | bc)
response_time_ms=$(echo "$response_time * 1000" | bc)

echo "实时数据API响应时间: ${response_time_ms%.*}ms"

if (( $(echo "$response_time < 1.0" | bc -l) )); then
    echo -e "${GREEN}✅ 响应时间良好${NC}"
else
    echo -e "${YELLOW}⚠️  响应时间较慢${NC}"
fi
echo ""

# 清理临时文件
rm -f /tmp/response.json /tmp/batch_response.json

# 显示测试结果
echo "==============================================="
echo "              测试结果汇总"
echo "==============================================="
echo "总测试数: $total_tests"
echo "通过测试: $passed_tests"
echo "失败测试: $((total_tests - passed_tests))"

if [ $passed_tests -eq $total_tests ]; then
    echo -e "${GREEN}🎉 所有测试通过！${NC}"
    exit 0
else
    echo -e "${RED}❌ 有测试失败，请检查系统状态${NC}"
    exit 1
fi
