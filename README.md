
# Polymarket 市场操纵异常检测系统

## 1. 项目概述

本项目针对 **Polymarket 预测市场** 构建全流程数据驱动异常检测系统，用于识别赔率异常波动、量价背离、洗盘交易、流动性操纵等典型市场操纵行为。

系统覆盖 **35+ 市场、8 个月**；小时级记录规模随爬虫更新变化，**以当前 `data_scraper/data/polymarket_clean.csv` 为准**（约 **22 万+** 行）。实现：

- 多源 API 自动化数据采集
- 标准化数据清洗与流动性分层
- 多层级异常检测算法融合
- 流动性分层验证与统计显著性检验
- 威胁模型与检测闭环验证

## 2. 系统架构（完整）

```plaintext
数据采集层 → 数据标准化层 → 异常检测层 → 决策融合层 → 实证分析层
```

**各层职责**

- **数据采集层**：从 Gamma / CLOB / Data API 爬取市场、价格、成交量、流动性数据
- **数据标准化层**：输出统一 9 字段结构化数据集 `polymarket_clean.csv`
- **异常检测层**：
  - `ZScoreDetector`（主检测器）
  - `VolumeDetector`（辅助检测器）
  - `ThresholdDetector`（兜底降级）
- **决策融合层**：
  - `ConflictResolver` 冲突解决
  - `ConfidenceCalculator` 置信度融合
  - `FusionDecisionEngine` 统一决策引擎
- **实证分析层**：高低流动性分层统计、显著性检验、假阳性风险分析

## 3. 数据集说明（以爬虫最终输出为准）

最终数据集共 **9 个字段**，全部由爬虫统一生成：

| 字段 | 类型 | 说明 |
|------|------|------|
| `market_id` | string | 市场唯一 ID |
| `market_name` | string | 市场标题（截断 80 字符） |
| `category` | string | political / sports / macro / crypto |
| `timestamp` | datetime | UTC 时间戳（小时级） |
| `yes_price` | float | YES 合约赔率（0~1） |
| `no_price` | float | NO 合约赔率（0~1） |
| `volume_usdc` | float | 小时成交量（USDC） |
| `liquidity_usdc` | float | 市场流动性（USDC） |
| `liquidity_tier` | string | high / low 流动性分级 |

## 4. 核心功能

### 4.1 数据采集与清洗

- 自动从 Polymarket 三大 API 获取数据
- 自动分类市场（政治 / 体育 / 宏观 / 加密）
- 自动按流动性高低分层
- 自动生成标准化清洗后数据集
- 完整 schema 校验，无缺失值

### 4.2 异常检测算法（已实现 4 类）

- **洗盘交易（WASH_TRADING）**：成交量激增 ≥200%，赔率波动 <5%
- **量价背离（VOLUME_PRICE_DIVERGENCE）**：量缩价涨 / 量增价跌
- **单边流动性操纵（UNILATERAL_LIQUIDITY）**：低流动性市场赔率剧烈波动
- **短期赔率爆炒（ODDS_MANIPULATION）**：短时间赔率暴涨暴跌

### 4.3 多层融合决策引擎

- 多检测器结果一致性增强置信度
- 不一致时加权投票决策
- 主检测器失败自动降级兜底
- 输出异常置信度 + 严重程度双评分

### 4.4 实证分析与验证

- 高低流动性市场异常率对比
- 新闻前异常波动统计检验
- 低流动性市场假阳性风险验证
- 统计显著性（p-value）验证

## 5. 核心结论（与 `run_analysis.py` 及 `analysis_results.csv` 一致）

**指标定义（pre-news rate）**  
由 `data_scraper/run_analysis.py` 计算，结果写入 `data_scraper/data/analysis_results.csv`：

1. **价格尖峰（spike）**：同一市场内，相邻两小时 `yes_price` 变化量 `|Δyes_price| > 0.05`（`SPIKE_THRESH`）。  
2. **pre-news 小时**：对每个 spike，将其前 **`PRE_NEWS_WINDOW`（2）个**小时行标记为 `is_pre_news = True`（模拟尖峰前的窗口）。  
3. **pre_news_rate**（分层）：该流动性层级（`liquidity_tier` 为 high 或 low）中，`is_pre_news = True` 的**行数 / 该层级全部小时行数**。

**当前数据下的数值（以仓库内 `analysis_results.csv` 为准）**

| 流动性层级 | 市场数 | 小时行数 | 尖峰行数 | pre-news 行数 | pre_news_rate | 两比例 Z 检验 p-value |
|------------|--------|----------|----------|---------------|---------------|------------------------|
| high | 20 | 115,200 | 199 | 346 | **0.30%**（0.0030） | **0.0612**（与 low 共用） |
| low | 19 | 109,440 | 169 | 283 | **0.26%**（0.0026） | 同上 |

- 高 vs 低流动性 pre-news 行占比差异：Z ≈ **1.87**，双侧检验 **p ≈ 0.061**，在 **α = 0.05** 下 **不拒绝「两比例相等」**。  
- **解读**：在该定义与样本下，分层间差异未达常规显著性；**流动性分层**仍作为检测与风控设计要素；低流动性市场因盘口较薄，工程上仍可通过提高触发阈值等方式抑制假阳性（见检测配置与威胁模型文档）。

## 6. 项目文件结构

```plaintext
group13_polymarket-signal-analysis/
├── anomaly_detection/                # 核心检测模块
│   ├── .idea/                        # IDE 配置文件
│   ├── config/                       # 配置文件目录
│   ├── core/                         # 核心工具与基础类
│   ├── detectors/                    # 各类异常检测器实现
│   ├── interfaces/                   # 接口定义
│   ├── models/                       # 模型与数据结构
│   ├── pipeline/                     # 检测流程流水线
│   ├── tests/                        # 单元测试用例
│   ├── validation/                   # 验证与评估模块
│   ├── __init__.py                   # 包初始化文件
│   └── api.py                        # 模块对外 API 接口
│
├── data_scraper/                     # 数据爬虫与分析模块
│   ├── data/                         # 数据集目录
│   │   ├── polymarket_clean.csv      # 标准化9字段数据集
│   │   └── analysis_results.csv      # 分析结果
│   ├── polymarket_fetch.py           # 数据爬虫（最终版）
│   ├── README.md                     # 爬虫模块说明文档
│   └── run_analysis.py               # 实证分析与统计检验
│
├── docs/                             # 项目文档目录
│   ├── data_quality_report.md        # 数据质量报告
│   ├── risk_validation.md            # 多维度风险验证
│   ├── test_mapping.md               # 测试映射文档
│   ├── threat_detection_cycle.md     # 威胁-检测闭环文档
│   └── threat_model_v3_final.md      # 最终版威胁模型
│
├── requirements.txt                  # 项目依赖清单
└── README.md                         # 项目总说明文档（本文件）
```


## 7. API 信息

| API | 用途 |
|-----|------|
| Gamma API | 市场元数据 |
| CLOB API | 价格时序数据 |
| Data API | 成交量与流动性 |

## 8. 团队分工

| 角色 | 负责模块 |
|------|----------|
| 成员 1 | 数据爬虫、数据 pipeline、清洗 |
| 成员 2 | 异常检测算法、多层检测器、融合引擎 |
| 成员 3 | 威胁模型、风险验证、测试映射、闭环文档 |
| 成员 4 | 实证分析、统计检验、结论输出 |
| 成员 5 | 整合、报告、PPT、最终交付 |

## 9. 项目亮点

- ✅ 真实 API 采集 + 标准化数据输出
- ✅ 多层检测器 + 融合决策，工业级架构
- ✅ 高低流动性分层，解决假阳性核心问题
- ✅ 威胁模型 ↔ 检测算法 ↔ 实证分析完全闭环
- ✅ 统计检验严谨，结论可解释
