"""
NLP风险因素提取模块

从死亡病例讨论文本中提取提到的高危因素。
基于jieba中文分词和正则匹配结合的策略。
"""

import re
import difflib
from typing import List, Dict, Set, Tuple, Optional
from dataclasses import dataclass

import jieba
import jieba.analyse
import jieba.posseg as pseg

from models import (
    RiskCategory,
    RiskExtractionResult,
    DeathDiscussion,
    RISK_CATEGORY_MAP,
    get_risk_category
)


# 缩写和口语化表达映射表（用于规范化提取结果）
ABBREVIATION_MAP: Dict[str, str] = {
    # 心血管系统
    "心衰": "心力衰竭",
    "呼衰": "呼吸衰竭",
    "心梗": "急性心肌梗死",
    "AMI": "急性心肌梗死",
    "ACS": "急性冠脉综合征",
    "室速": "室性心动过速",
    "室颤": "心室颤动",
    "房颤": "心房颤动",
    "传导阻滞": "房室传导阻滞",
    "夹层": "主动脉夹层",
    # 呼吸系统
    "VAP": "呼吸机相关肺炎",
    "ALI": "急性肺损伤",
    # 凝血系统
    "DIC": "弥散性血管内凝血",
    "CRRT": "持续肾脏替代治疗",
    # 多器官
    "MODS": "多器官功能障碍综合征",
    "MOF": "多器官功能衰竭",
    "SIRS": "全身炎症反应综合征",
    "ARDS": "急性呼吸窘迫综合征",
    # 神经系统
    "AIS": "急性缺血性脑卒中",
    "ICH": "脑出血",
    "SAH": "蛛网膜下腔出血",
    # 感染相关
    "MRSA": "耐甲氧西林金黄色葡萄球菌感染",
    "ESBL": "超广谱β-内酰胺酶",
    "CRE": "耐碳青霉烯类肠杆菌科细菌感染",
    # 代谢
    "DKA": "糖尿病酮症酸中毒",
    "HHS": "高渗性高血糖状态",
    # 肾功能
    "AKI": "急性肾损伤",
    "CKD": "慢性肾脏病",
    "ESRD": "终末期肾病",
    # 其他
    "ICU": "重症监护室",
    "VTE": "静脉血栓栓塞症",
    "DVT": "深静脉血栓形成",
    "PE": "肺栓塞",
    "GIB": "消化道出血",
    "UGIB": "上消化道出血",
    "LGIB": "下消化道出血",
    "肝衰": "肝功能衰竭",
    "呼衰": "呼吸衰竭",
    "肾衰": "肾功能衰竭",
    "心源性休克": "心源性休克",
    "脓毒性休克": "感染性休克",
    "胰性脑病": "胰性脑病",
    "尿毒症脑病": "尿毒症脑病",
}


# 高危因素词典 - 按类别组织
RISK_FACTOR_DICTIONARY: Dict[RiskCategory, List[str]] = {
    RiskCategory.SURGICAL: [
        "手术并发症", "支架内血栓", "支架内血栓形成", "冠脉穿孔", "无复流现象",
        "心脏压塞", "术后出血", "吻合口漏", "切口感染", "术中损伤",
        "麻醉意外", "介入治疗并发症", "微创手术并发症", "腔镜手术并发症"
    ],
    RiskCategory.INFECTION: [
        "肺部感染", "多重耐药菌感染", "重症感染", "感染性休克", "预防性用药缺失",
        "预防性抗真菌治疗缺失", "预防性抗真菌治疗", "胰周感染", "腹腔感染",
        "泌尿系统感染", "导管相关感染", "血行感染", "脓毒症", "真菌感染",
        "细菌耐药", "院内感染", "呼吸机相关肺炎", "呼吸机相关性肺炎"
    ],
    RiskCategory.MEDICATION: [
        "用药错误", "抗凝监测缺失", "抗凝出血风险", "血小板反应性检测缺失",
        "药物过敏", "药物中毒", "药物相互作用", "剂量错误", "给药途径错误",
        "用药时间错误", "化疗药物毒性", "靶向药物不良反应", "免疫治疗不良反应",
        "抗凝药物选择", "抗凝强度", "阿司匹林抵抗", "氯吡格雷抵抗",
        "抗生素使用不当", "抗菌药物选择", "药物不良反应", "药物副作用"
    ],
    RiskCategory.DIAGNOSTIC: [
        "诊断延误", "出血转化预测缺失", "出血转化预测因素", "误诊", "漏诊",
        "检查不及时", "检查结果回报延迟", "影像学漏诊", "病理诊断延误",
        "基因检测延误", "疾病分期延误", "病情评估不足", "诊断延迟",
        "检查延误", "辅助检查延误"
    ],
    RiskCategory.MONITORING: [
        "监测缺失", "术后监测缺失", "术后监测", "持续血糖监测缺失", "持续血糖监测",
        "无创呼吸机使用时长", "血小板反应性检测", "心电监护缺失", "生命体征监测缺失",
        "出入量记录", "尿量监测", "血流动力学监测", "呼吸功能监测",
        "监护不到位", "监测不到位", "观察不仔细"
    ],
    RiskCategory.NUTRITION: [
        "营养支持缺失", "营养支持", "营养评估缺失", "化疗前营养评估", "肠内营养启动时机",
        "透析间期饮食管理", "透析间期饮食管理缺失", "营养不良", "低蛋白血症",
        "营养风险筛查", "营养素补充", "肠外营养", "微量元素缺乏",
        "营养补充不足", "营养支持不足", "蛋白质补充不足"
    ],
    RiskCategory.COAGULATION: [
        "凝血功能障碍", "CRRT管路凝血", "抗凝方案缺失", "抗凝方案选择",
        "凝血功能异常", "血小板减少", "血小板增多", "凝血时间延长",
        "DIC", "弥漫性血管内凝血", "纤维蛋白原降低", "抗凝过度",
        "凝血功能紊乱", "出凝血功能障碍"
    ],
    RiskCategory.RESPIRATORY: [
        "呼吸衰竭", "呼吸衰竭加重", "肺性脑病", "ARDS", "俯卧位通气",
        "俯卧位通气操作规范", "呼吸机脱机困难", "镇静镇痛方案缺失",
        "呼吸机相关性肺损伤", "气胸", "胸腔积液", "肺水肿", "肺栓塞",
        "痰液引流", "排痰困难", "误吸", "吸入性肺炎", "急性呼吸窘迫综合征",
        "低氧血症", "高碳酸血症", "呼吸困难", "呼吸停止", "呼吸骤停"
    ],
    RiskCategory.CARDIOVASCULAR: [
        "急性心衰", "心源性休克", "冠脉病变", "冠脉病变严重程度", "脑出血转化",
        "心律失常", "血栓栓塞", "急性心肌梗死", "心力衰竭", "心功能不全",
        "心脏骤停", "恶性心律失常", "室性心动过速", "心室颤动", "房室传导阻滞",
        "主动脉夹层", "动脉瘤破裂", "心包填塞", "心脏破裂", "心包填塞",
        "心功能衰竭", "心肌梗死", "心绞痛", "冠脉痉挛"
    ],
    RiskCategory.NEUROLOGICAL: [
        "脑疝", "脑出血", "症状性颅内出血", "低血糖脑病", "脑梗死",
        "缺血性脑卒中", "出血性脑卒中", "蛛网膜下腔出血", "脑水肿",
        "癫痫持续状态", "意识障碍", "昏迷", "谵妄", "神经功能缺损",
        "脑功能障碍", "中枢神经系统感染", "脑病", "认知功能障碍"
    ],
    RiskCategory.RENAL: [
        "急性肾损伤", "透析低血压", "透析液温度异常", "肾功能衰竭",
        "慢性肾脏病", "尿毒症", "透析相关并发症", "血液透析", "腹膜透析",
        "肾替代治疗", "血肌酐升高", "少尿", "无尿", "电解质紊乱",
        "肾功能障碍", "肾功能异常", "肾脏功能衰竭", "透析并发症"
    ],
    RiskCategory.HEMATOLOGICAL: [
        "骨髓抑制", "粒细胞缺乏", "发热性中性粒细胞减少", "出血风险",
        "血栓事件", "贫血", "血小板减少症", "白细胞减少", "中性粒细胞减少",
        "淋巴细胞减少", "全血细胞减少", "凝血因子缺乏", "血友病",
        "血液系统并发症", "凝血障碍", "血小板功能异常"
    ],
    RiskCategory.GASTROINTESTINAL: [
        "上消化道大出血", "食管胃底静脉曲张", "肝性脑病", "消化道出血",
        "下消化道出血", "应激性溃疡", "胃黏膜病变", "肠梗阻", "肠穿孔",
        "腹腔出血", "腹膜炎", "胰腺炎", "胆道感染", "肝功能衰竭",
        "胃肠道出血", "消化道溃疡", "肝肾综合征"
    ],
    RiskCategory.METABOLIC: [
        "高钾血症", "电解质紊乱", "低钾血症", "高钠血症", "低钠血症",
        "高钙血症", "低钙血症", "高血糖", "低血糖", "糖尿病酮症酸中毒",
        "高渗性昏迷", "代谢性酸中毒", "代谢性碱中毒", "呼吸性酸中毒",
        "呼吸性碱中毒", "酸碱平衡紊乱", "代谢性脑病", "高氨血症"
    ],
    RiskCategory.OTHER: [
        "多器官功能障碍", "多器官功能衰竭", "MODS", "MOF", "弥散性血管内凝血",
        "休克", "低血容量性休克", "过敏性休克", "全身炎症反应综合征",
        "SIRS", "ICU获得性衰弱", "谵妄", "ICU综合征", "深静脉血栓形成",
        "压疮", "失禁性皮炎", "医疗器械相关压力损伤",
        "多器官功能不全", "MOD", "中毒性脑病", "药物性脑损伤"
    ]
}


# 构建风险因素查找集合（用于快速匹配）
ALL_RISK_FACTORS: Set[str] = set()
for factors in RISK_FACTOR_DICTIONARY.values():
    ALL_RISK_FACTORS.update(factors)


# 否定词列表（用于识别否定表达）- 扩展版
NEGATION_WORDS = [
    # 基础否定词
    "未", "无", "不", "非", "未出现", "无明显", "未见", "不存在",
    "否认", "排除", "阴性", "正常", "未发现", "未检测到",
    # 扩展否定词
    "未提及", "未讨论", "未说明", "未提及", "未记录", "未观察到",
    "未出现", "未发生", "未见到", "未找到", "未确诊",
    "无证据", "无表现", "无异常", "无并发症", "无副作用",
    "不存在", "不可能", "排除", "可排除", "已排除",
    "未见明显", "未见异常", "未发现明显", "未发现异常",
    "未提示", "未提示有", "无提示", "无任何提示",
    "缺失", "不存在", "缺乏", "缺少", "未给予",
    "未进行", "未做", "未实施", "未开展",
    # 双重否定（表示肯定）
    "无不", "没有不", "并非未", "并非不"
]


# 否定模式正则（用于更精确地识别否定表达）
NEGATION_PATTERNS = [
    # 基本否定词 + 风险因素
    (r"(未|无|不|非|未出现|未见|不存在|未发现)[^，。,]*?(风险因素|并发症|休克|衰竭|障碍|减少|增多|升高|降低|缺失|异常|延误|错误)", True),
    # 排除 + 风险因素
    (r"(排除|除外|不包括)[^，。,]*?(风险因素|并发症|休克|衰竭|障碍|减少|增多|升高|降低|缺失|异常|延误|错误)", True),
    # 否定词 + 风险因素（更精确的模式）
    (r"(未提及|未讨论|未说明|未记录)[^，。,]*?(肺|心|脑|肾|肝|凝血|感染|出血|休克|衰竭|障碍|减少|增多|升高|降低|缺失|异常|延误|错误)", True),
]


# 风险因素共现模式（同一句话中同时提到的模式）
RISK_COHORT_PATTERNS = [
    (r"([^\s，,。；;、\n]+并发症)", ["并发症"]),
    (r"(多[重器]?器官功能[障碍衰竭不全])", ["多器官功能障碍", "多器官功能衰竭", "多器官功能不全"]),
    (r"(感染性休克|脓毒症休克|脓毒性休克)", ["感染性休克", "脓毒症"]),
    (r"(呼吸机相关肺炎|VAP|呼吸机相关性肺炎)", ["呼吸机相关肺炎"]),
    (r"(导管相关血流感染|CRBSI|导管相关感染)", ["导管相关感染"]),
    (r"(急性呼吸窘迫综合征|ARDS)", ["急性呼吸窘迫综合征"]),
    (r"(弥散性血管内凝血|DIC)", ["弥散性血管内凝血"]),
    (r"(多器官功能障碍综合征|MODS)", ["多器官功能障碍综合征"]),
    (r"(糖尿病酮症酸中毒|DKA)", ["糖尿病酮症酸中毒"]),
    (r"(高渗性高血糖状态|HHS)", ["高渗性高血糖状态"]),
    (r"(持续肾脏替代治疗|CRRT)", ["持续肾脏替代治疗"]),
    (r"(急性肾损伤|AKI)", ["急性肾损伤"]),
    (r"(慢性肾脏病|CKD)", ["慢性肾脏病"]),
    (r"(急性冠脉综合征|ACS)", ["急性冠脉综合征"]),
    (r"(深静脉血栓形成|DVT)", ["深静脉血栓形成"]),
    (r"(肺栓塞|PE)", ["肺栓塞"]),
    (r"(上消化道大出血|UGIB)", ["上消化道大出血"]),
    (r"(下消化道大出血|LGIB)", ["下消化道大出血"]),
]


@dataclass
class ExtractionConfig:
    """提取配置"""
    min_risk_factor_length: int = 2  # 最小风险因素长度
    max_risk_factor_length: int = 12  # 最大风险因素长度
    use_keyword_extraction: bool = True  # 是否使用关键词提取
    top_k_keywords: int = 20  # 提取的关键词数量
    enable_negation_detection: bool = True  # 是否启用否定检测
    enable_fuzzy_matching: bool = True  # 是否启用模糊匹配
    fuzzy_threshold: float = 0.85  # 模糊匹配阈值 (0-1)
    enable_abbreviation_expansion: bool = True  # 是否启用缩写扩展


class NLPExtractor:
    """
    NLP风险因素提取器

    使用jieba分词和正则匹配结合的方式从文本中提取风险因素。
    """

    def __init__(self, config: Optional[ExtractionConfig] = None):
        """
        初始化提取器

        Args:
            config: 提取配置，None则使用默认配置
        """
        self.config = config or ExtractionConfig()

        # 初始化jieba词典
        self._setup_jieba()

        # 编译正则表达式
        self._compile_regex()

        # 初始化缩写映射（反转：简称->全称）
        self._init_abbreviation_map()

    def _setup_jieba(self):
        """设置jieba分词词典"""
        # 添加领域特定词汇到jieba用户词典
        for factors in RISK_FACTOR_DICTIONARY.values():
            for factor in factors:
                jieba.add_word(factor, freq=1000, tag='n')

        # 添加一些常见搭配
        additional_words = [
            "高危因素", "危险因素", "风险因素", "并发症", "不良反应",
            "毒性反应", "器官功能", "多器官", "凝血功能", "免疫功能"
        ]
        for word in additional_words:
            jieba.add_word(word, freq=500, tag='n')

        # 添加缩写词到jieba
        for abbrev in ABBREVIATION_MAP.keys():
            jieba.add_word(abbrev, freq=800, tag='n')
        for full_form in ABBREVIATION_MAP.values():
            jieba.add_word(full_form, freq=800, tag='n')

    def _compile_regex(self):
        """编译常用的正则表达式"""
        # 括号内容（用于排除括号内的风险因素）
        self.bracket_pattern = re.compile(r'[（\(][^）\)]*[）\)]')

        # 医疗术语后缀
        self.term_suffix_pattern = re.compile(
            r'[缺失遗漏延误错误异常障碍失调紊乱综合征症]'
        )

        # 编译否定模式
        self.negation_patterns = []
        for pattern_str, is_negation in NEGATION_PATTERNS:
            try:
                compiled = re.compile(pattern_str)
                self.negation_patterns.append((compiled, is_negation))
            except re.error:
                pass  # Skip invalid patterns

    def _init_abbreviation_map(self):
        """初始化缩写映射表"""
        # 反转映射：简称 -> 全称
        self.abbrev_to_full = {}
        for abbrev, full in ABBREVIATION_MAP.items():
            self.abbrev_to_full[abbrev.lower()] = full
            self.abbrev_to_full[abbrev] = full

    def extract_from_text(self, text: str) -> RiskExtractionResult:
        """
        从单条讨论文本中提取风险因素

        Args:
            text: 讨论文本内容

        Returns:
            RiskExtractionResult: 提取结果
        """
        if not text or not text.strip():
            return RiskExtractionResult(
                original_text=text,
                extracted_risks=[],
                categories=[],
                confidence_scores={}
            )

        # 清理文本（去除括号内容，避免干扰）
        cleaned_text = self._clean_text(text)

        # 方法1：词典匹配
        dict_matches = self._dictionary_match(cleaned_text)

        # 方法2：正则匹配
        regex_matches = self._regex_match(cleaned_text)

        # 方法3：关键词提取（可选）
        keyword_matches = []
        if self.config.use_keyword_extraction:
            keyword_matches = self._keyword_extract(cleaned_text)

        # 合并词典匹配、正则匹配、关键词匹配结果
        all_matches = self._merge_results([dict_matches, regex_matches, keyword_matches])

        # 过滤否定表达（在缩写扩展之前进行，以正确处理"未出现心衰"类情况）
        if self.config.enable_negation_detection:
            all_matches = self._filter_negations(text, all_matches)

        # 方法4：缩写扩展（可选）- 在否定过滤之后进行
        if self.config.enable_abbreviation_expansion:
            abbrev_matches = self._abbreviation_match(cleaned_text)
            # _abbreviation_match returns List[Tuple[str, int]]
            # 缩写匹配结果也要进行否定检测
            if self.config.enable_negation_detection:
                # _filter_negations expects List[str]
                abbrev_factors_only = [factor for factor, _ in abbrev_matches]
                abbrev_factors_filtered = self._filter_negations(text, abbrev_factors_only)
                # 合并到all_matches
                for f in abbrev_factors_filtered:
                    if f not in all_matches:
                        all_matches.append(f)
            else:
                for factor, _ in abbrev_matches:
                    if factor not in all_matches:
                        all_matches.append(factor)

        # 方法5：模糊匹配（可选）- 对未匹配到的词进行模糊匹配
        if self.config.enable_fuzzy_matching:
            all_matches = self._fuzzy_match(text, all_matches)

        # 去重并获取类别
        unique_factors = list(set(all_matches))
        categories = [get_risk_category(factor) for factor in unique_factors]

        # 计算置信度
        confidence_scores = self._calculate_confidence(
            text, cleaned_text, unique_factors, dict_matches, regex_matches
        )

        return RiskExtractionResult(
            original_text=text,
            extracted_risks=unique_factors,
            categories=categories,
            confidence_scores=confidence_scores
        )

    def extract_from_discussion(self, discussion: DeathDiscussion) -> RiskExtractionResult:
        """
        从DeathDiscussion对象中提取风险因素

        Args:
            discussion: 死亡讨论记录对象

        Returns:
            RiskExtractionResult: 提取结果
        """
        return self.extract_from_text(discussion.discussion_text)

    def extract_batch(self, texts: List[str]) -> List[RiskExtractionResult]:
        """
        批量提取风险因素

        Args:
            texts: 文本列表

        Returns:
            提取结果列表
        """
        return [self.extract_from_text(text) for text in texts]

    def _clean_text(self, text: str) -> str:
        """
        清理文本

        Args:
            text: 原始文本

        Returns:
            清理后的文本
        """
        # 替换换行符为空格
        text = re.sub(r'[\n\r]+', ' ', text)

        # 规范化空格
        text = re.sub(r'\s+', ' ', text)

        return text.strip()

    def _dictionary_match(self, text: str) -> List[Tuple[str, int]]:
        """
        词典匹配

        Args:
            text: 文本

        Returns:
            [(匹配的风险因素, 起始位置), ...]
        """
        matches = []

        # 按长度从长到短排序，避免短匹配干扰长匹配
        sorted_factors = sorted(ALL_RISK_FACTORS, key=len, reverse=True)

        # 构建最短匹配（SMART）算法
        text_lower = text  # 中文文本无需转小写

        for factor in sorted_factors:
            if len(factor) < self.config.min_risk_factor_length:
                continue

            # 使用正则进行精确匹配（考虑全角半角）
            pattern = re.escape(factor)
            for match in re.finditer(pattern, text_lower):
                start = match.start()
                end = match.end()
                matches.append((factor, start))

        return matches

    def _regex_match(self, text: str) -> List[Tuple[str, int]]:
        """
        正则匹配

        Args:
            text: 文本

        Returns:
            [(匹配的风险因素, 起始位置), ...]
        """
        matches = []

        for pattern_str, factors in RISK_COHORT_PATTERNS:
            pattern = re.compile(pattern_str)
            for match in pattern.finditer(text):
                matched_text = match.group(1)
                # 映射回标准风险因素名称
                for factor in factors:
                    if factor in matched_text or matched_text in factor:
                        matches.append((factor, match.start()))
                        break

        return matches

    def _keyword_extract(self, text: str) -> List[Tuple[str, int]]:
        """
        使用jieba关键词提取

        Args:
            text: 文本

        Returns:
            [(关键词, 位置), ...]
        """
        matches = []

        # 使用TF-IDF提取关键词
        keywords = jieba.analyse.extract_tags(text, topK=self.config.top_k_keywords, withWeight=True)

        for keyword, weight in keywords:
            # 检查关键词是否在风险因素词典中
            if keyword in ALL_RISK_FACTORS:
                # 查找在文本中的位置
                start = text.find(keyword)
                if start >= 0:
                    matches.append((keyword, start))

        return matches

    def _abbreviation_match(self, text: str) -> List[Tuple[str, int]]:
        """
        缩写匹配 - 将文本中的缩写转换为标准风险因素名称

        Args:
            text: 文本

        Returns:
            [(标准风险因素, 位置), ...]
        """
        matches = []

        for abbrev, full_form in self.abbrev_to_full.items():
            if len(abbrev) < 2:  # 跳过太短的缩写
                continue

            # 使用正则进行精确匹配
            pattern = re.escape(abbrev)
            for match in re.finditer(pattern, text):
                start = match.start()
                # 检查是否已存在该全称的匹配（避免重复）
                if full_form not in [m[0] for m in matches]:
                    matches.append((full_form, start))

        return matches

    def _fuzzy_match(self, original_text: str, already_matched: List[str]) -> List[str]:
        """
        模糊匹配 - 对已匹配结果进行模糊扩展

        Args:
            original_text: 原始文本
            already_matched: 已匹配到的风险因素列表

        Returns:
            扩展后的风险因素列表
        """
        if not already_matched:
            return already_matched

        # 对文本进行分词
        words = list(jieba.cut(original_text))
        words = [w.strip() for w in words if w.strip()]

        fuzzy_matches = list(already_matched)
        matched_set = set(already_matched)

        for word in words:
            if len(word) < 2:
                continue

            # 跳过已经是标准风险因素的词
            if word in ALL_RISK_FACTORS:
                continue

            # 与词典中的风险因素进行模糊匹配
            for factor in ALL_RISK_FACTORS:
                if factor in matched_set:
                    continue

                # 计算相似度
                similarity = difflib.SequenceMatcher(None, word, factor).ratio()

                # 如果相似度超过阈值
                if similarity >= self.config.fuzzy_threshold:
                    # 进一步验证：在原始文本中能找到这个词
                    if word in original_text:
                        fuzzy_matches.append(factor)
                        matched_set.add(factor)
                        break

        return fuzzy_matches

    def _merge_results(
        self,
        result_lists: List[List[Tuple[str, int]]]
    ) -> List[str]:
        """
        合并多个匹配结果

        Args:
            result_lists: 多个匹配结果列表

        Returns:
            合并后的风险因素列表
        """
        factors = []

        for result_list in result_lists:
            for factor, _ in result_list:
                if factor not in factors:
                    factors.append(factor)

        return factors

    def _filter_negations(self, original_text: str, factors: List[str]) -> List[str]:
        """
        过滤否定表达的风险因素

        Args:
            original_text: 原始文本
            factors: 检测到的风险因素列表

        Returns:
            过滤后的风险因素列表
        """
        if not factors:
            return factors

        filtered_factors = []

        for factor in factors:
            # 查找风险因素在文本中的位置
            pattern = re.escape(factor)
            matches = list(re.finditer(pattern, original_text))

            is_negated = False

            for match in matches:
                # 获取该匹配前后的上下文（扩大窗口以捕获更多模式）
                start = max(0, match.start() - 20)
                end = min(len(original_text), match.end() + 10)
                context = original_text[start:end]

                # 方法1：检查是否有否定词
                for neg_word in NEGATION_WORDS:
                    if neg_word in context:
                        # 检查否定词是否在风险因素之前
                        neg_pos = context.find(neg_word)
                        factor_pos = context.find(factor)
                        if 0 <= neg_pos < factor_pos:
                            is_negated = True
                            break

                # 方法2：使用编译的否定模式进行更精确的检测
                if not is_negated and hasattr(self, 'negation_patterns'):
                    for neg_pattern, _ in self.negation_patterns:
                        if neg_pattern.search(context):
                            is_negated = True
                            break

                # 方法3：检查特定的双重否定模式（表示肯定）
                if not is_negated:
                    # 检查 "无不"、"没有不" 等双重否定
                    double_neg_pattern = re.compile(r'(无不|没有不|并非未|并非不|没有未)')
                    if double_neg_pattern.search(context):
                        # 双重否定表示肯定，不应过滤
                        is_negated = False
                    else:
                        # 检查常见的否定+风险因素模式
                        for neg_prefix in ['未', '无', '不', '非']:
                            # 匹配 "未X" 但后面跟着的是否定语境
                            neg_context_pattern = re.compile(
                                rf'{neg_prefix}[^，。,，、]*?(风险因素|并发症|问题|异常|障碍|衰竭)'
                            )
                            if neg_context_pattern.search(context):
                                # 查找否定词后面的风险因素
                                neg_matches = neg_context_pattern.finditer(context)
                                for nm in neg_matches:
                                    # 如果 "未" 后面直接跟风险因素类别词，可能是否定
                                    following_text = context[nm.start():nm.end()]
                                    if neg_prefix in following_text[:2]:
                                        is_negated = True
                                        break

                if is_negated:
                    break

            if not is_negated:
                filtered_factors.append(factor)

        return filtered_factors

    def _calculate_confidence(
        self,
        original_text: str,
        cleaned_text: str,
        factors: List[str],
        dict_matches: List[Tuple[str, int]],
        regex_matches: List[Tuple[str, int]]
    ) -> Dict[str, float]:
        """
        计算各风险因素的置信度

        Args:
            original_text: 原始文本
            cleaned_text: 清理后的文本
            factors: 检测到的风险因素列表
            dict_matches: 词典匹配结果
            regex_matches: 正则匹配结果

        Returns:
            {风险因素: 置信度}
        """
        confidence_scores = {}

        for factor in factors:
            # 基础分数
            base_score = 0.5

            # 词典匹配加分
            if any(f == factor for f, _ in dict_matches):
                base_score += 0.3

            # 正则匹配加分
            if any(f == factor for f, _ in regex_matches):
                base_score += 0.2

            # 计算在文本中出现的次数（归一化）
            count = len(re.findall(re.escape(factor), cleaned_text))
            count_score = min(count * 0.05, 0.2)  # 最多加0.2

            # 综合得分
            confidence = min(base_score + count_score, 1.0)
            confidence_scores[factor] = round(confidence, 3)

        return confidence_scores


def extract_risk_factors(
    text: str,
    config: Optional[ExtractionConfig] = None
) -> RiskExtractionResult:
    """
    快捷函数：从文本中提取风险因素

    Args:
        text: 讨论文本
        config: 配置

    Returns:
        提取结果
    """
    extractor = NLPExtractor(config)
    return extractor.extract_from_text(text)


def extract_risk_factors_batch(
    texts: List[str],
    config: Optional[ExtractionConfig] = None
) -> List[RiskExtractionResult]:
    """
    批量提取风险因素

    Args:
        texts: 文本列表
        config: 配置

    Returns:
        提取结果列表
    """
    extractor = NLPExtractor(config)
    return extractor.extract_batch(texts)


if __name__ == "__main__":
    # 测试代码
    test_texts = [
        "患者男性，65岁，因急性心肌梗死入院，住院期间出现肺部感染，呼吸衰竭加重，抢救无效死亡。讨论认为：1. 肺部感染考虑与患者免疫力低下有关；2. 呼吸衰竭考虑为ARDS；3. 未出现心脏压塞等并发症。",
        "女性患者，72岁，糖尿病肾病透析过程中出现透析低血压，伴有急性心衰，最终因多器官功能障碍综合征死亡。",
        "讨论指出：患者术后出现凝血功能障碍，监测缺失，未能及时发现血小板减少。"
    ]

    print("=" * 60)
    print("NLP风险因素提取测试")
    print("=" * 60)

    extractor = NLPExtractor()

    for i, text in enumerate(test_texts):
        print(f"\n【测试文本 {i+1}】")
        print(f"原文: {text[:80]}...")
        print("-" * 40)

        result = extractor.extract_from_text(text)

        print(f"提取到 {len(result.extracted_risks)} 个风险因素:")
        for risk in result.extracted_risks:
            category = get_risk_category(risk)
            confidence = result.confidence_scores.get(risk, 0)
            print(f"  - {risk} [{category.value}] (置信度: {confidence:.2f})")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)