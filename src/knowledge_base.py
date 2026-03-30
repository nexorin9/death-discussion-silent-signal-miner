"""
临床知识库模块

基于ICD编码和临床指南构建应讨论的高危因素知识库。
"""

import json
import os
from dataclasses import dataclass, field
from typing import List, Dict, Set, Optional, Any
from pathlib import Path


# 常见死因与高危因素映射表
CAUSE_OF_DEATH_RISK_MAP: Dict[str, List[str]] = {
    "急性心肌梗死": [
        "急性心衰", "冠脉病变严重程度", "支架内血栓形成", "抗凝监测",
        "血小板反应性检测", "心脏压塞", "心源性休克", "术后监测",
        "抗凝与出血风险平衡"
    ],
    "脑出血": [
        "脑疝", "出血转化预测因素", "颅内压监测", "血压管理", "抗凝相关出血"
    ],
    "脑梗死": [
        "症状性颅内出血", "出血转化预测因素", "溶栓时间窗",
        "血管再通后高灌注", "卒中相关性肺炎"
    ],
    "慢阻肺急性加重": [
        "呼吸衰竭加重", "肺部感染", "多重耐药菌感染", "营养支持",
        "预防性用药", "无创呼吸机使用时长", "俯卧位通气规范", "肠内营养启动时机"
    ],
    "肺炎": [
        "ARDS", "俯卧位通气", "肺性脑病", "呼吸机脱机困难",
        "镇静镇痛方案", "多重耐药菌感染", "预防性抗真菌治疗"
    ],
    "肺癌": [
        "骨髓抑制", "重症感染", "化疗前营养评估", "预防性抗真菌治疗",
        "免疫相关不良反应"
    ],
    "肝硬化": [
        "上消化道大出血", "食管胃底静脉曲张", "肝性脑病",
        "自发性腹膜炎", "电解质紊乱"
    ],
    "急性胰腺炎": [
        "胰周感染", "感染性休克", "肠内营养启动时机", "器官衰竭",
        "腹腔间隔室综合征"
    ],
    "慢性肾功能不全": [
        "透析低血压", "透析液温度异常", "透析间期高钾血症",
        "透析间期饮食管理", "血管通路血栓", "贫血管理"
    ],
    "糖尿病": [
        "低血糖脑病", "持续血糖监测", "糖尿病酮症酸中毒",
        "心脑血管事件", "糖尿病足"
    ],
    "急性白血病": [
        "粒细胞缺乏", "发热性中性粒细胞减少", "感染性休克",
        "预防性抗真菌治疗", "出血风险", "血栓事件"
    ],
    "多器官功能障碍综合征": [
        "急性肾损伤", "CRRT管路凝血", "抗凝方案选择", "感染性休克",
        "凝血功能障碍", "营养支持", "血糖控制", "镇静镇痛"
    ],
    "心房颤动": [
        "脑出血转化", "抗凝出血风险", "血栓栓塞", "抗凝监测", "出血预测评分"
    ],
    "肺栓塞": [
        "急性右心衰", "休克", "呼吸衰竭", "再灌注治疗时机", "抗凝治疗"
    ],
    "主动脉夹层": [
        "主动脉破裂", "心包填塞", "脏器缺血", "截瘫", "急性肾衰竭"
    ],
    "脓毒症": [
        "感染性休克", "多器官功能障碍", "凝血功能障碍",
        "液体复苏时机", "抗生素使用时机"
    ],
    "急性肝衰竭": [
        "肝性脑病", "凝血功能障碍", "感染", "肝肾综合征", "电解质紊乱"
    ],
}

# 科室与应讨论高危因素映射表
DEPARTMENT_RISK_MAP: Dict[str, Dict[str, List[str]]] = {
    "心内科": {
        "急性心肌梗死": [
            "急性心衰", "冠脉病变严重程度", "支架内血栓形成", "抗凝监测",
            "血小板反应性检测", "心脏压塞", "心源性休克", "术后监测",
            "抗凝与出血风险平衡"
        ],
        "心房颤动": [
            "脑出血转化", "抗凝出血风险", "血栓栓塞", "抗凝监测", "出血预测评分"
        ],
        "肺栓塞": [
            "急性右心衰", "休克", "呼吸衰竭", "再灌注治疗时机", "抗凝治疗"
        ],
        "主动脉夹层": [
            "主动脉破裂", "心包填塞", "脏器缺血", "截瘫", "急性肾衰竭"
        ],
    },
    "神经内科": {
        "脑出血": [
            "脑疝", "出血转化预测因素", "颅内压监测", "血压管理", "抗凝相关出血"
        ],
        "脑梗死": [
            "症状性颅内出血", "出血转化预测因素", "溶栓时间窗",
            "血管再通后高灌注", "卒中相关性肺炎"
        ],
    },
    "呼吸科": {
        "慢阻肺急性加重": [
            "呼吸衰竭加重", "肺部感染", "多重耐药菌感染", "营养支持",
            "预防性用药", "无创呼吸机使用时长", "俯卧位通气规范", "肠内营养启动时机"
        ],
        "肺炎": [
            "ARDS", "俯卧位通气", "肺性脑病", "呼吸机脱机困难",
            "镇静镇痛方案", "多重耐药菌感染", "预防性抗真菌治疗"
        ],
        "肺癌": [
            "骨髓抑制", "重症感染", "化疗前营养评估", "预防性抗真菌治疗",
            "免疫相关不良反应"
        ],
        "肺栓塞": [
            "急性右心衰", "休克", "呼吸衰竭", "再灌注治疗时机", "抗凝治疗"
        ],
    },
    "消化科": {
        "肝硬化": [
            "上消化道大出血", "食管胃底静脉曲张", "肝性脑病",
            "自发性腹膜炎", "电解质紊乱"
        ],
        "急性胰腺炎": [
            "胰周感染", "感染性休克", "肠内营养启动时机", "器官衰竭",
            "腹腔间隔室综合征"
        ],
        "急性肝衰竭": [
            "肝性脑病", "凝血功能障碍", "感染", "肝肾综合征", "电解质紊乱"
        ],
    },
    "肾内科": {
        "慢性肾功能不全": [
            "透析低血压", "透析液温度异常", "透析间期高钾血症",
            "透析间期饮食管理", "血管通路血栓", "贫血管理"
        ],
    },
    "内分泌科": {
        "糖尿病": [
            "低血糖脑病", "持续血糖监测", "糖尿病酮症酸中毒",
            "心脑血管事件", "糖尿病足"
        ],
    },
    "血液科": {
        "急性白血病": [
            "粒细胞缺乏", "发热性中性粒细胞减少", "感染性休克",
            "预防性抗真菌治疗", "出血风险", "血栓事件"
        ],
    },
    "ICU": {
        "多器官功能障碍综合征": [
            "急性肾损伤", "CRRT管路凝血", "抗凝方案选择", "感染性休克",
            "凝血功能障碍", "营养支持", "血糖控制", "镇静镇痛"
        ],
        "脓毒症": [
            "感染性休克", "多器官功能障碍", "凝血功能障碍",
            "液体复苏时机", "抗生素使用时机"
        ],
        "急性胰腺炎": [
            "胰周感染", "感染性休克", "肠内营养启动时机", "器官衰竭",
            "腹腔间隔室综合征"
        ],
    },
}

# 科室列表
DEPARTMENTS = list(DEPARTMENT_RISK_MAP.keys())

# 所有病种列表
ALL_DISEASES: Set[str] = set()
for diseases in DEPARTMENT_RISK_MAP.values():
    ALL_DISEASES.update(diseases.keys())
ALL_DISEASES.update(CAUSE_OF_DEATH_RISK_MAP.keys())

# 所有高危因素集合
ALL_RISK_FACTORS: Set[str] = set()
for risks in CAUSE_OF_DEATH_RISK_MAP.values():
    ALL_RISK_FACTORS.update(risks)
for dept_data in DEPARTMENT_RISK_MAP.values():
    for risks in dept_data.values():
        ALL_RISK_FACTORS.update(risks)


@dataclass
class KnowledgeBaseEntry:
    """知识库条目"""
    disease: str
    department: str
    risk_factors: List[str]
    source: str
    category: str = "临床指南"  # 临床指南、ICD编码、专家共识等

    def to_dict(self) -> Dict[str, Any]:
        return {
            "disease": self.disease,
            "department": self.department,
            "risk_factors": self.risk_factors,
            "source": self.source,
            "category": self.category
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KnowledgeBaseEntry":
        return cls(
            disease=data["disease"],
            department=data["department"],
            risk_factors=data["risk_factors"],
            source=data.get("source", ""),
            category=data.get("category", "临床指南")
        )


class ClinicalKnowledgeBase:
    """
    临床知识库类

    管理和操作应讨论高危因素的知识库。
    """

    def __init__(self):
        self.entries: List[KnowledgeBaseEntry] = []
        self._build_default_knowledge()

    def _build_default_knowledge(self):
        """从默认映射表构建知识库"""
        # 从科室-病种-高危因素映射构建
        for department, diseases in DEPARTMENT_RISK_MAP.items():
            for disease, risks in diseases.items():
                entry = KnowledgeBaseEntry(
                    disease=disease,
                    department=department,
                    risk_factors=risks,
                    source=self._get_default_source(disease),
                    category="临床指南"
                )
                self.entries.append(entry)

        # 从死因-高危因素映射构建（补充没有科室信息的数据）
        for disease, risks in CAUSE_OF_DEATH_RISK_MAP.items():
            # 检查是否已存在
            existing_diseases = [e.disease for e in self.entries]
            if disease not in existing_diseases:
                entry = KnowledgeBaseEntry(
                    disease=disease,
                    department="",
                    risk_factors=risks,
                    source=self._get_default_source(disease),
                    category="临床指南"
                )
                self.entries.append(entry)

    def _get_default_source(self, disease: str) -> str:
        """获取默认来源依据"""
        sources = {
            "急性心肌梗死": "中华医学会心血管病学分会急性心肌梗死指南",
            "脑出血": "2022年中国脑出血诊疗指南",
            "脑梗死": "2023年中国急性缺血性脑卒中诊治指南",
            "慢阻肺急性加重": "2023年GOLD指南",
            "肺炎": "2022年中国成人社区获得性肺炎诊治指南",
            "肺癌": "2023年CSCO肺癌诊疗指南",
            "肝硬化": "2022年中国肝硬化诊治指南",
            "急性胰腺炎": "2023年中国急性胰腺炎诊治指南",
            "慢性肾功能不全": "2023年KDIGO慢性肾脏病指南",
            "糖尿病": "2023年中国糖尿病防治指南",
            "急性白血病": "2023年NCCN急性白血病指南",
            "多器官功能障碍综合征": "2023年中国ICU诊疗指南",
            "心房颤动": "2022年中国心房颤动诊治指南",
        }
        return sources.get(disease, "临床指南")

    def get_risks_by_department(self, department: str) -> Dict[str, List[str]]:
        """获取指定科室的所有病种高危因素"""
        result = {}
        for entry in self.entries:
            if entry.department == department:
                result[entry.disease] = entry.risk_factors
        return result

    def get_risks_by_disease(self, disease: str) -> List[str]:
        """获取指定病种的高危因素列表"""
        for entry in self.entries:
            if entry.disease == disease:
                return entry.risk_factors
        return []

    def get_all_risks_for_department(self, department: str) -> List[str]:
        """获取指定科室所有病种的高危因素（去重）"""
        risks_set: Set[str] = set()
        for entry in self.entries:
            if entry.department == department:
                risks_set.update(entry.risk_factors)
        return list(risks_set)

    def get_all_expected_risks(self) -> Set[str]:
        """获取所有预期应讨论的高危因素"""
        risks_set: Set[str] = set()
        for entry in self.entries:
            risks_set.update(entry.risk_factors)
        return risks_set

    def get_departments_for_disease(self, disease: str) -> List[str]:
        """获取指定病种对应的科室列表"""
        return [entry.department for entry in self.entries if entry.disease == disease and entry.department]

    def search_risk_factor(self, risk_keyword: str) -> List[KnowledgeBaseEntry]:
        """搜索包含关键词的风险因素条目"""
        results = []
        risk_keyword_lower = risk_keyword.lower()
        for entry in self.entries:
            for risk in entry.risk_factors:
                if risk_keyword_lower in risk.lower():
                    results.append(entry)
                    break
        return results

    def add_entry(self, entry: KnowledgeBaseEntry):
        """添加知识库条目"""
        # 检查是否已存在相同条目
        for i, existing in enumerate(self.entries):
            if existing.disease == entry.disease and existing.department == entry.department:
                # 合并风险因素
                combined = list(set(existing.risk_factors + entry.risk_factors))
                self.entries[i].risk_factors = combined
                return
        self.entries.append(entry)

    def remove_entry(self, disease: str, department: str) -> bool:
        """移除知识库条目"""
        for i, entry in enumerate(self.entries):
            if entry.disease == disease and entry.department == department:
                self.entries.pop(i)
                return True
        return False

    def update_entry(self, disease: str, department: str, new_risks: List[str], new_source: str = ""):
        """更新知识库条目"""
        for entry in self.entries:
            if entry.disease == disease and entry.department == department:
                entry.risk_factors = new_risks
                if new_source:
                    entry.source = new_source
                return True
        return False

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "entries": [entry.to_dict() for entry in self.entries],
            "total_entries": len(self.entries),
            "all_risk_factors": list(ALL_RISK_FACTORS)
        }

    def to_json(self, filepath: str):
        """保存知识库到JSON文件"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, filepath: str) -> "ClinicalKnowledgeBase":
        """从JSON文件加载知识库"""
        kb = cls()
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            kb.entries = [KnowledgeBaseEntry.from_dict(e) for e in data.get("entries", [])]
        return kb

    @classmethod
    def from_csv(cls, csv_path: str) -> "ClinicalKnowledgeBase":
        """从CSV文件加载知识库"""
        kb = cls()
        kb.entries = []  # 清空默认条目，从CSV加载

        import csv
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                entry = KnowledgeBaseEntry(
                    disease=row.get("病种", ""),
                    department=row.get("科室", ""),
                    risk_factors=[r.strip() for r in row.get("应讨论的高危因素", "").split(";") if r.strip()],
                    source=row.get("来源依据", ""),
                    category="临床指南"
                )
                if entry.disease:  # 只添加有效的条目
                    kb.entries.append(entry)
        return kb

    def get_statistics(self) -> Dict[str, Any]:
        """获取知识库统计信息"""
        dept_count: Dict[str, int] = {}
        disease_count = len(set(e.disease for e in self.entries))

        for entry in self.entries:
            if entry.department:
                dept_count[entry.department] = dept_count.get(entry.department, 0) + 1

        return {
            "total_entries": len(self.entries),
            "total_diseases": disease_count,
            "total_departments": len(dept_count),
            "department_distribution": dept_count,
            "total_unique_risks": len(self.get_all_expected_risks())
        }


def extract_risks_from_guideline_text(text: str) -> List[str]:
    """
    从临床指南文本中提取关键风险因素

    这是一个简单的基于关键词匹配的提取函数。
    实际生产环境中可能需要更复杂的NLP处理。

    Args:
        text: 指南文本内容

    Returns:
        提取到的高危因素列表
    """
    extracted = []
    text_lower = text.lower()

    # 高危因素关键词列表（与ALL_RISK_FACTORS对应）
    risk_keywords = list(ALL_RISK_FACTORS)

    for risk in risk_keywords:
        if risk.lower() in text_lower:
            if risk not in extracted:
                extracted.append(risk)

    return extracted


def build_knowledge_base_from_icd(icd_code: str, disease_name: str, department: str) -> List[str]:
    """
    基于ICD编码构建高危因素列表（模拟函数）

    实际应用中，这里可以接入ICD编码数据库或知识图谱。

    Args:
        icd_code: ICD编码
        disease_name: 病种名称
        department: 科室

    Returns:
        高危因素列表
    """
    # 如果在已知映射表中，直接返回
    if disease_name in CAUSE_OF_DEATH_RISK_MAP:
        return CAUSE_OF_DEATH_RISK_MAP[disease_name]

    # 否则返回空列表，实际应用中可以从ICD数据库查询
    return []


def get_importance_level(risk_factor: str, disease: str) -> str:
    """
    根据风险因素和病种获取重要性等级

    Args:
        risk_factor: 风险因素
        disease: 病种

    Returns:
        重要性等级：关键、重要、中等、一般
    """
    # 关键风险因素（通常与死亡直接相关）
    critical_risks = {
        "感染性休克", "多器官功能障碍", "急性心衰", "心源性休克",
        "脑疝", "呼吸衰竭加重", "急性肾损伤", "凝血功能障碍"
    }

    # 重要风险因素（显著影响预后）
    high_risks = {
        "支架内血栓形成", "心脏压塞", "无复流现象", "出血转化预测因素",
        "溶栓时间窗", "多重耐药菌感染", "骨髓抑制", "肝性脑病"
    }

    if risk_factor in critical_risks:
        return "关键"
    elif risk_factor in high_risks:
        return "重要"
    else:
        return "中等"


if __name__ == "__main__":
    # 测试代码
    kb = ClinicalKnowledgeBase()
    print(f"知识库统计: {kb.get_statistics()}")

    # 保存到JSON
    kb.to_json("data/knowledge_base.json")
    print("知识库已保存到 data/knowledge_base.json")

    # 测试从CSV加载
    if os.path.exists("data/sample_clinical_knowledge.csv"):
        kb_csv = ClinicalKnowledgeBase.from_csv("data/sample_clinical_knowledge.csv")
        print(f"从CSV加载的知识库统计: {kb_csv.get_statistics()}")