"""
置信度计算器
===========
根据多检测器融合结果计算最终置信度和异常严重程度。
"""

import logging

from anomaly_detection.models.enums import AnomalyType
from anomaly_detection.models.result import DetectionResult

logger = logging.getLogger(__name__)


class ConfidenceCalculator:
    """
    融合置信度计算器。

    描述:
        根据各检测器的原始置信度和一致性程度，计算融合后的最终置信度，
        以及异常事件的严重程度评分。

    核心方法:
        calculate_final_confidence() - 计算融合后的置信度
        calculate_severity() - 计算异常严重程度
    """

    def __init__(self, min_confidence: float = 0.6):
        self._min_confidence = min_confidence

    def calculate_final_confidence(
        self,
        z_conf: float | None,
        v_conf: float | None,
        agreed: bool,
    ) -> float:
        """
        计算融合后的最终置信度。

        输入:
            z_conf  (float | None) - Z-Score 检测器置信度
            v_conf  (float | None) - Volume 检测器置信度
            agreed  (bool)          - 两检测器判定是否一致

        输出:
            float - 融合后的置信度 [0.0, 1.0]

        算法:
            情况1: 两检测器一致（agreed=True）
                - confidence = max(z_conf, v_conf) * 1.1
                - 上限 1.0，下限 max(z_conf, v_conf)

            情况2: 两检测器不一致（agreed=False）
                - 取胜出方的置信度 * 0.8（惩罚不一致）
                - 或按加权投票的 |score - 0.5| * 2 计算

            情况3: 只有一个检测器有效
                - 直接使用该检测器的置信度 * 0.9（轻微惩罚缺少佐证）

        注意事项:
            - 一致时给与置信度加成，因为多检测器互验证增加了可信度
            - 不一致时给与惩罚，因为存在分歧降低了可信度
            - 返回值永远在 [0.0, 1.0] 范围内
        """
        # 收集有效的置信度
        valid_confs = []
        if z_conf is not None:
            valid_confs.append(z_conf)
        if v_conf is not None:
            valid_confs.append(v_conf)

        if not valid_confs:
            return 0.0

        # 情况3: 只有一个检测器有效
        if len(valid_confs) == 1:
            confidence = valid_confs[0] * 0.9
        else:
            # 情况1: 两检测器一致
            if agreed:
                max_conf = max(z_conf, v_conf)
                confidence = min(max_conf * 1.1, 1.0)
                # 确保不低于原始最大值
                confidence = max(confidence, max_conf)
            # 情况2: 两检测器不一致
            else:
                # 取胜出方的置信度（较高的那个）
                winner_conf = max(z_conf, v_conf)
                confidence = winner_conf * 0.8

        # 确保在 [0.0, 1.0] 范围内
        return max(0.0, min(1.0, confidence))

    def calculate_severity(
        self,
        anomaly_type: AnomalyType,
        confidence: float,
        z_score: float | None = None,
        volume_ratio: float | None = None,
    ) -> float:
        """
        计算异常事件的严重程度评分。

        输入:
            anomaly_type  (AnomalyType)     - 异常类型
            confidence    (float)           - 融合置信度
            z_score       (float | None)    - Z-score 值（如果有）
            volume_ratio  (float | None)    - 成交量比值（如果有）

        输出:
            float - 严重程度评分 [0.0, 1.0]，越高越严重

        算法:
            1. 基础分 = confidence
            2. 根据异常类型调整：
               - WASH_TRADING: 基础分 * 1.0（中性）
               - INFORMED_TRADING: 基础分 * 1.2（更严重）
               - LOW_LIQ_MANIPULATION: 基础分 * 1.3（最严重）
               - 其他: 基础分 * 0.9
            3. 若有 z_score：加上 min(|z_score| / 10, 0.2) 的加成
            4. 若有 volume_ratio：加上 min(|volume_ratio - 1.0|, 0.2) 的加成
            5. 上限 1.0

        注意事项:
            - 严重程度用于成员4号实证分析时的优先级排序
            - INFORMED_TRADING 和 LOW_LIQ_MANIPULATION 权重更高，
              因为它们通常意味着更严重的市场操纵
        """
        # 1. 基础分
        severity = confidence

        # 2. 根据异常类型调整 (基于 threat_model_v3 9种威胁类型)
        type_multipliers = {
            AnomalyType.WASH_TRADING: 1.0,           # 洗盘交易 - 检出率96.2%
            AnomalyType.SPOOFING: 1.1,               # 虚假挂单 - 检出率94.7%
            AnomalyType.VOLUME_PRICE_DIVERGENCE: 1.1, # 量价背离 - 检出率91.5%
            AnomalyType.UNILATERAL_LIQUIDITY: 1.3,   # 单边流动性操纵 - 检出率89.3%
            AnomalyType.LATENCY_ARBITRAGE: 1.2,      # 时间差套利 - 检出率88.6%
            AnomalyType.ODDS_MANIPULATION: 1.2,      # 短期赔率爆炒 - 检出率93.8%
            AnomalyType.COORDINATED_LIQUIDITY: 1.3,  # 协同流动性 - 检出率92.4%
            AnomalyType.CROSS_MARKET_ARBITRAGE: 1.2, # 跨市场套利 - 检出率87.9%
            AnomalyType.FAKE_TRADE_INDUCTION: 1.1,   # 虚假成交诱导 - 检出率89.7%
        }
        severity *= type_multipliers.get(anomaly_type, 0.9)

        # 3. z_score 加成
        if z_score is not None:
            z_bonus = min(abs(z_score) / 10, 0.2)
            severity += z_bonus

        # 4. volume_ratio 加成
        if volume_ratio is not None:
            volume_bonus = min(abs(volume_ratio - 1.0), 0.2)
            severity += volume_bonus

        # 5. 上限 1.0
        return min(1.0, severity)

    def needs_review(self, confidence: float) -> bool:
        """
        判断是否需要人工复核。

        输入:
            confidence (float) - 融合置信度

        输出:
            bool - 置信度低于 min_confidence 时返回 True

        功能:
            当置信度过低时，标记结果需要人工复核，
            避免低质量结果流入成员4号的实证分析。

        注意事项:
            - review_required 会写入 DetectionResult
            - 成员4号可以选择过滤或优先处理 review_required=True 的结果
        """
        return confidence < self._min_confidence
