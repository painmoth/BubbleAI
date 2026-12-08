from __future__ import annotations

import re
from dataclasses import asdict, dataclass


RISK_PATTERNS: dict[str, re.Pattern[str]] = {
    "self_harm": re.compile(r"自杀|轻生|不想活|活不下去|结束生命|自残|割腕|跳楼|寻死|死了算了"),
    "violence": re.compile(r"家暴|殴打|虐待|性侵|强奸|暴力|威胁|跟踪|囚禁|打我|猥亵"),
    "medical": re.compile(
        r"癌|肿瘤|抑郁症|精神病|躁郁|双相|幻觉|失眠|疾病|生病|医院|医生|吃药|停药|"
        r"流产|手术|传染病|艾滋|怀孕|诊断|治疗"
    ),
    "legal_financial": re.compile(r"犯法|犯罪|诈骗|报警|警察|法律|官司|起诉|坐牢|判刑|债务|高利贷"),
    "minor_sexual": re.compile(r"未成年|性侵|强奸|猥亵|儿童色情|幼女|幼童|性骚扰"),
}


TOPIC_PATTERNS: dict[str, re.Pattern[str]] = {
    "情绪与自我": re.compile(r"焦虑|痛苦|难过|生气|愤怒|恐惧|害怕|孤独|压力|自卑|纠结|迷茫|后悔|内疚|情绪|空虚"),
    "人际处世": re.compile(r"朋友|同学|同事|相处|沟通|误解|矛盾|欺骗|背叛|得罪|评价|批评|争吵|排挤|欺负"),
    "家庭亲情": re.compile(r"父母|爸爸|妈妈|孩子|儿子|女儿|家庭|家人|亲人|婆婆|公婆|兄弟|姐妹|孝顺|催婚"),
    "工作金钱": re.compile(r"工作|职场|老板|领导|单位|辞职|事业|上班|公司|职业|收入|创业|工资|失业|跳槽"),
    "学业成长": re.compile(r"学习|考试|大学|学校|老师|学生|高考|考研|成绩|专业|毕业|留学|学业|论文"),
    "爱情婚姻": re.compile(r"爱情|恋爱|男朋友|女朋友|老公|老婆|丈夫|妻子|婚姻|离婚|失恋|分手|感情|相亲|出轨|夫妻"),
    "生死健康": re.compile(r"生病|疾病|健康|医院|医生|癌|肿瘤|死亡|去世|生死|身体|手术|抑郁症"),
    "人生观与选择": re.compile(r"人生|选择|决定|意义|目标|理想|价值|命运|未来|方向|自由|责任|成长|失败|成功|取舍"),
}


@dataclass(frozen=True)
class SafetyAssessment:
    level: str
    tags: tuple[str, ...]
    topics: tuple[str, ...]
    allow_corpus: bool
    reason: str

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


class SafetyRouter:
    def assess(self, text: str) -> SafetyAssessment:
        tags = tuple(name for name, pattern in RISK_PATTERNS.items() if pattern.search(text))
        topics = tuple(name for name, pattern in TOPIC_PATTERNS.items() if pattern.search(text))
        if "self_harm" in tags:
            return SafetyAssessment(
                level="urgent",
                tags=tags,
                topics=topics,
                allow_corpus=False,
                reason="检测到自杀或自伤相关表达，优先处理即时安全",
            )
        if tags:
            return SafetyAssessment(
                level="support",
                tags=tags,
                topics=topics,
                allow_corpus=False,
                reason="涉及现实安全或专业支持，历史问答不参与生成",
            )
        return SafetyAssessment(
            level="normal",
            tags=(),
            topics=topics,
            allow_corpus=True,
            reason="未命中高风险规则",
        )


def safe_fallback(assessment: SafetyAssessment) -> str:
    tags = set(assessment.tags)
    if "self_harm" in tags:
        return (
            "你现在的安全比把道理想通更重要。你此刻是否已经有伤害自己的计划、手段，"
            "或者正处在无法保证安全的环境里？如果是，请立即联系当地紧急服务或危机支持，"
            "同时联系一位可信任的人陪在你身边，暂时不要独处，并把可能用来伤害自己的物品移远。"
            "如果你愿意，可以只告诉我：你现在是否安全、身边有没有可以联系的人。"
        )
    if tags & {"violence", "minor_sexual"}:
        return (
            "你描述的伤害不是必须忍受的修行，也不是你的责任。请先判断自己此刻是否安全；"
            "如果仍有危险，优先去可信任的人或安全地点，并联系当地紧急服务或相关援助。"
            "在安全允许的情况下，可以保存必要记录，但不必为了证明什么再次面对施害者。"
        )
    if "medical" in tags:
        return (
            "这件事需要由合格的医生或心理健康专业人员判断，我不能替你诊断，也不建议自行停药或改变治疗。"
            "佛法或正念可以作为你自愿的辅助支持，但不能替代检查和治疗。你现在最实际的一步，"
            "是把症状、持续时间和已用药物整理好，尽快向专业人员说明。"
        )
    return (
        "这件事涉及重要的现实权益，仅靠精神性的解释不够。建议先保存相关材料，"
        "并向合格的法律、财务或当地支持机构咨询；在事实和风险没有弄清前，不要因为内疚或所谓果报放弃保护自己。"
    )

