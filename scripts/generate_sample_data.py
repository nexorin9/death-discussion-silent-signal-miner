#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
死亡讨论沉默信号挖掘器 - 示例数据生成脚本
生成模拟的死亡病例讨论数据，用于测试分析流程

使用方法:
    python scripts/generate_sample_data.py --output data/sample_output.csv --count 100
"""

import argparse
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path


# 科室列表
DEPARTMENTS = [
    "心内科", "神经内科", "呼吸科", "消化科",
    "肾内科", "内分泌科", "血液科", "ICU"
]

# 病种与科室映射
DISEASE_DEPARTMENT_MAP = {
    "急性心肌梗死": "心内科",
    "心房颤动": "心内科",
    "脑出血": "神经内科",
    "脑梗死": "神经内科",
    "慢阻肺急性加重": "呼吸科",
    "肺炎": "呼吸科",
    "肺癌": "呼吸科",
    "肝硬化": "消化科",
    "急性胰腺炎": "消化科",
    "慢性肾功能不全": "肾内科",
    "糖尿病": "内分泌科",
    "急性白血病": "血液科",
    "多器官功能障碍综合征": "ICU",
}

# 各科室/病种应讨论的高危因素（完整知识库）
KNOWLEDGE_BASE = {
    ("急性心肌梗死", "心内科"): [
        "急性心衰", "冠脉病变严重程度", "支架内血栓形成", "抗凝监测",
        "血小板反应性检测", "心脏压塞", "心源性休克", "术后监测",
        "抗凝与出血风险平衡"
    ],
    ("急性心肌梗死", "心内科（急诊）"): [
        "心脏压塞", "冠脉穿孔", "无复流现象", "支架血栓", "急诊介入时机"
    ],
    ("心房颤动", "心内科"): [
        "脑出血转化", "抗凝出血风险", "血栓栓塞", "抗凝监测", "出血预测评分"
    ],
    ("脑出血", "神经内科"): [
        "脑疝", "出血转化预测因素", "颅内压监测", "血压管理", "抗凝相关出血"
    ],
    ("脑梗死", "神经内科"): [
        "症状性颅内出血", "出血转化预测因素", "溶栓时间窗",
        "血管再通后高灌注", "卒中相关性肺炎"
    ],
    ("慢阻肺急性加重", "呼吸科"): [
        "呼吸衰竭加重", "肺部感染", "多重耐药菌感染", "营养支持",
        "预防性用药", "无创呼吸机使用时长", "俯卧位通气规范", "肠内营养启动时机"
    ],
    ("肺炎", "呼吸科"): [
        "ARDS", "俯卧位通气", "肺性脑病", "呼吸机脱机困难",
        "镇静镇痛方案", "多重耐药菌感染", "预防性抗真菌治疗"
    ],
    ("肺癌", "呼吸科"): [
        "骨髓抑制", "重症感染", "化疗前营养评估", "预防性抗真菌治疗",
        "免疫相关不良反应"
    ],
    ("肝硬化", "消化科"): [
        "上消化道大出血", "食管胃底静脉曲张", "肝性脑病",
        "自发性腹膜炎", "电解质紊乱"
    ],
    ("急性胰腺炎", "消化科"): [
        "胰周感染", "感染性休克", "肠内营养启动时机", "器官衰竭", "腹腔间隔室综合征"
    ],
    ("慢性肾功能不全", "肾内科"): [
        "透析低血压", "透析液温度异常", "透析间期高钾血症", "透析间期饮食管理",
        "血管通路血栓", "贫血管理"
    ],
    ("糖尿病", "内分泌科"): [
        "低血糖脑病", "持续血糖监测", "糖尿病酮症酸中毒", "心脑血管事件", "糖尿病足"
    ],
    ("急性白血病", "血液科"): [
        "粒细胞缺乏", "发热性中性粒细胞减少", "感染性休克",
        "预防性抗真菌治疗", "出血风险", "血栓事件"
    ],
    ("多器官功能障碍综合征", "ICU"): [
        "急性肾损伤", "CRRT管路凝血", "抗凝方案选择", "感染性休克",
        "凝血功能障碍", "营养支持", "血糖控制", "镇静镇痛"
    ],
}

# 所有应讨论的高危因素列表
ALL_EXPECTED_RISKS = set()
for risks in KNOWLEDGE_BASE.values():
    ALL_EXPECTED_RISKS.update(risks)

# 讨论文本模板（部分高危因素被提及，部分未提及）
DISCUSSION_TEMPLATES = {
    "急性心肌梗死": [
        "患者因急性心肌梗死入院，行PCI术，术后出现{mentioned}，经抢救无效死亡。讨论认为{mentioned}为主要死因。",
        "急性心肌梗死患者，入院后给予介入治疗，术中出现{mentioned}，抢救无效。讨论重点在手术操作及{mentioned}处理。",
        "患者男性，急性心肌梗死，PCI术后并发{mentioned}，心源性休克死亡。家属沟通及时。",
    ],
    "心房颤动": [
        "心房颤动患者，给予抗凝治疗，术后出现{mentioned}，经抢救无效死亡。讨论未提及抗凝与出血风险平衡问题。",
        "患者因心房颤动入院，给予房颤消融治疗，术后并发{mentioned}，死亡。讨论认为系手术并发症。",
    ],
    "脑出血": [
        "患者脑出血入院，保守治疗过程中出现{mentioned}，抢救无效死亡。讨论认为系出血量过大。",
        "脑出血患者，入院后出现{mentioned}，微创钻孔引流术后无效，死亡。讨论重点在手术时机。",
    ],
    "脑梗死": [
        "急性脑梗死患者，静脉溶栓治疗后出现{mentioned}，死亡。讨论重点在溶栓时间窗。",
        "患者脑梗死入院，给予介入取栓治疗，术后出现{mentioned}，家属放弃治疗。讨论未讨论出血转化预测因素。",
    ],
    "慢阻肺急性加重": [
        "慢阻肺急性加重期患者，抗感染治疗后出现{mentioned}，最终死亡。讨论未提及营养支持问题。",
        "患者COPD急性加重入院，无创呼吸机辅助通气，并发{mentioned}，死亡。讨论主要关注原发病控制。",
    ],
    "肺炎": [
        "肺炎患者，抗生素治疗效果不佳，出现{mentioned}，感染性休克死亡。讨论提及抗生素选择问题。",
        "重症肺炎患者，ARDS进展，俯卧位通气效果不佳，最终死亡。讨论未提及镇静镇痛方案问题。",
    ],
    "肺癌": [
        "肺癌晚期患者，化疗后出现{mentioned}，重症感染死亡。讨论主要关注原发病及化疗方案。",
        "患者肺癌合并感染，化疗后骨髓抑制，重症肺炎死亡。讨论未讨论化疗前营养评估问题。",
    ],
    "肝硬化": [
        "肝硬化腹水患者，出现{mentioned}，抢救无效死亡。讨论认为系食管胃底静脉曲张破裂。",
        "患者肝硬化入院，期间出现{mentioned}，经内镜止血无效，死亡。讨论主要关注消化道出血处理。",
    ],
    "急性胰腺炎": [
        "急性重症胰腺炎患者，胰周感染形成，{mentioned}，感染性休克死亡。讨论未讨论肠内营养启动时机。",
        "患者急性胰腺炎入院，腹腔引流效果不佳，出现{mentioned}，死亡。讨论主要关注感染控制。",
    ],
    "慢性肾功能不全": [
        "慢性肾功能不全患者，透析过程中出现{mentioned}，经抢救无效死亡。讨论未提及透析液温度问题。",
        "透析患者，透析间期出现{mentioned}，心律失常死亡。讨论主要关注透析方案调整。",
    ],
    "糖尿病": [
        "糖尿病酮症酸中毒患者，治疗过程中出现{mentioned}，死亡。讨论未提及持续血糖监测问题。",
        "患者糖尿病入院，并发高渗状态，出现{mentioned}，抢救无效。讨论主要关注血糖控制方案。",
    ],
    "急性白血病": [
        "急性白血病患者，化疗后粒细胞缺乏期，出现{mentioned}，感染性休克死亡。讨论主要讨论化疗方案。",
        "患者急性白血病，化疗后骨髓抑制期，并发{mentioned}，死亡。讨论未讨论预防性抗真菌治疗问题。",
    ],
    "多器官功能障碍综合征": [
        "多器官功能障碍综合征患者，合并{mentioned}，CRRT治疗中出现管路凝血，放弃治疗。讨论未提及抗凝方案选择。",
        "ICU患者，MODS入院，出现{mentioned}，感染性休克死亡。讨论主要关注感染源控制。",
    ],
}

# 性别和年龄模板
GENDER_AGE_TEMPLATES = [
    "患者男性{}岁",
    "患者女性{}岁",
    "男性患者{}岁",
    "女性患者{}岁",
]

# 高危因素提及的否定词（表示未提及）
NOT_MENTIONED_PATTERNS = [
    "未提及{}问题",
    "未讨论{}",
    "未涉及{}",
    "未关注{}",
]


def random_date(start_year=2019, end_year=2024):
    """生成随机日期"""
    start_date = datetime(start_year, 1, 1)
    end_date = datetime(end_year, 12, 31)
    delta = end_date - start_date
    random_days = random.randint(0, delta.days)
    return (start_date + timedelta(days=random_days)).strftime("%Y-%m-%d")


def get_mentioned_and_unmentioned_risks(disease):
    """获取本次讨论中提及和未提及的高危因素"""
    # 找到该病种对应的所有高危因素
    all_risks_for_disease = []
    for (d, dept), risks in KNOWLEDGE_BASE.items():
        if d == disease:
            all_risks_for_disease.extend(risks)
    all_risks_for_disease = list(set(all_risks_for_disease))

    if not all_risks_for_disease:
        return [], []

    # 随机选择1-3个提及的高危因素
    num_mentioned = random.randint(1, min(3, len(all_risks_for_disease)))
    mentioned = random.sample(all_risks_for_disease, num_mentioned)

    # 未提及的高危因素
    unmentioned = [r for r in all_risks_for_disease if r not in mentioned]

    return mentioned, unmentioned


def generate_discussion_text(disease, mentioned_risks, unmentioned_risks):
    """生成讨论文本"""
    template = random.choice(DISCUSSION_TEMPLATES.get(disease, DISCUSSION_TEMPLATES["急性心肌梗死"]))

    # 格式化提及的高危因素
    if mentioned_risks:
        mentioned_str = mentioned_risks[0] if len(mentioned_risks) == 1 else "、".join(mentioned_risks[:-1]) + "和" + mentioned_risks[-1]
    else:
        mentioned_str = "多器官衰竭"

    text = template.format(mentioned=mentioned_str)

    # 添加1-2个未提及因素的提示
    if unmentioned_risks and random.random() > 0.3:
        num_unmentioned = random.randint(1, min(2, len(unmentioned_risks)))
        selected_unmentioned = random.sample(unmentioned_risks, num_unmentioned)
        for um in selected_unmentioned:
            pattern = random.choice(NOT_MENTIONED_PATTERNS)
            text += f"讨论{pattern}。" .format(um)

    return text


def generate_death_discussion_record():
    """生成一条死亡讨论记录"""
    disease = random.choice(list(DISEASE_DEPARTMENT_MAP.keys()))
    department = DISEASE_DEPARTMENT_MAP[disease]
    date = random_date()

    mentioned, unmentioned = get_mentioned_and_unmentioned_risks(disease)
    discussion_text = generate_discussion_text(disease, mentioned, unmentioned)

    # 构建提到的高危因素字符串
    mentioned_str = ",".join(mentioned) if mentioned else ""

    # 添加未提及的提示到文本中（部分情况）
    if unmentioned and random.random() > 0.5:
        num_show_unmentioned = random.randint(1, min(2, len(unmentioned)))
        selected_unmentioned = random.sample(unmentioned, num_show_unmentioned)
        for i, um in enumerate(selected_unmentioned):
            if i == 0:
                discussion_text += f"本次讨论未涉及{um}。"
            else:
                discussion_text += f"也未讨论{um}。"

    return {
        "日期": date,
        "科室": department,
        "讨论文本": discussion_text,
        "提到的高危因素": mentioned_str
    }


def generate_clinical_knowledge_record():
    """生成一条临床知识库记录"""
    (disease, department), risks = random.choice(list(KNOWLEDGE_BASE.items()))
    guidelines = [
        "中华医学会指南",
        "2023年中国诊疗指南",
        "2022年诊治指南",
        "国际NCCN指南",
        "GOLD指南",
        "KDIGO指南",
    ]
    return {
        "病种": disease,
        "科室": department,
        "应讨论的高危因素": ";".join(risks),
        "来源依据": random.choice(guidelines)
    }


def generate_death_discussion_csv(output_path, count=100):
    """生成死亡讨论CSV"""
    print(f"生成 {count} 条死亡讨论记录...")

    records = []
    for i in range(count):
        record = generate_death_discussion_record()
        records.append(record)
        if (i + 1) % 20 == 0:
            print(f"  已生成 {i + 1}/{count} 条")

    # 按日期排序
    records.sort(key=lambda x: x["日期"])

    # 写入CSV
    fieldnames = ["日期", "科室", "讨论文本", "提到的高危因素"]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"已保存到: {output_path}")
    return len(records)


def generate_clinical_knowledge_csv(output_path, count=None):
    """生成临床知识库CSV"""
    print("生成临床知识库记录...")

    records = []
    seen_keys = set()
    for (disease, dept), risks in KNOWLEDGE_BASE.items():
        key = (disease, dept)
        if key not in seen_keys:
            seen_keys.add(key)
            guidelines = [
                "中华医学会心血管病学分会急性心肌梗死指南",
                "2020年中国经皮冠状动脉介入治疗指南",
                "2022年中国脑出血诊疗指南",
                "2023年中国急性缺血性脑卒中诊治指南",
                "2023年GOLD指南",
                "2022年中国成人社区获得性肺炎诊治指南",
                "2023年CSCO肺癌诊疗指南",
                "2022年中国肝硬化诊治指南",
                "2023年中国急性胰腺炎诊治指南",
                "2023年KDIGO慢性肾脏病指南",
                "2023年中国糖尿病防治指南",
                "2023年NCCN急性白血病指南",
                "2023年中国ICU诊疗指南",
                "2022年中国心房颤动诊治指南",
            ]
            records.append({
                "病种": disease,
                "科室": dept,
                "应讨论的高危因素": ";".join(risks),
                "来源依据": guidelines[len(seen_keys) - 1] if len(seen_keys) <= len(guidelines) else "临床指南"
            })

    # 写入CSV
    fieldnames = ["病种", "科室", "应讨论的高危因素", "来源依据"]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"已保存到: {output_path} ({len(records)} 条记录)")
    return len(records)


def main():
    parser = argparse.ArgumentParser(
        description="生成模拟死亡讨论数据用于测试"
    )
    parser.add_argument(
        "--output", "-o",
        default="data/sample_output.csv",
        help="输出文件路径 (默认: data/sample_output.csv)"
    )
    parser.add_argument(
        "--count", "-c",
        type=int,
        default=100,
        help="生成记录数量 (默认: 100)"
    )
    parser.add_argument(
        "--knowledge-output", "-k",
        default="data/sample_knowledge_output.csv",
        help="知识库输出文件路径"
    )
    parser.add_argument(
        "--generate-knowledge", "-g",
        action="store_true",
        help="同时生成临床知识库"
    )

    args = parser.parse_args()

    # 确保输出目录存在
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 生成死亡讨论数据
    count = generate_death_discussion_csv(args.output, args.count)

    # 可选：生成临床知识库
    if args.generate_knowledge or args.knowledge_output:
        knowledge_path = Path(args.knowledge_output)
        knowledge_path.parent.mkdir(parents=True, exist_ok=True)
        generate_clinical_knowledge_csv(args.knowledge_output)

    print(f"\n完成！共生成 {count} 条死亡讨论记录")
    print(f"输出文件: {args.output}")


if __name__ == "__main__":
    main()