from __future__ import annotations

import re
from dataclasses import dataclass


PROFILE_VERSION = "dilemma-v2"


MOVE_PROFILES: dict[str, tuple[str, str]] = {
    "外境转内心": (
        "把幸福、自我价值或安全感寄托于他人、外境和结果",
        "不否认外境，把判断与着力点转回自己的内心、动机和建设",
    ),
    "果转因": (
        "反复追问已经形成的结果，期待直接控制结果",
        "承认已成之果，把注意力放到今天仍能种下的条件",
    ),
    "长期熏习": (
        "希望用一次决定或技巧立刻改变长期形成的习惯",
        "从临时对治转向日常积累与长期训练",
    ),
    "价值排序": (
        "在多个愿望和代价之间摇摆，没有分清轻重",
        "澄清真正重视的价值以及愿意承担的代价",
    ),
    "扩大时空": (
        "把一次或一段时间的结果扩大为整个人生的判决",
        "把眼光放回更长的生命尺度，重新判断眼前得失",
    ),
    "利他转化": (
        "困在个人得失中，痛苦不断围绕自我循环",
        "在安全自愿的前提下把经历转化为理解和帮助他人的能力",
    ),
    "逆境为道用": (
        "只把逆境看作否定和损失，经验无法被消化",
        "不合理化伤害，但把已经发生的经历转成成长材料",
    ),
    "回到当下": (
        "被过去和不可验证的未来占据，离开了眼前生活",
        "停止无尽推演，回到当下能够看清和处理的事情",
    ),
    "事实感觉分离": (
        "把感受、猜测和自我评价直接当成客观事实",
        "区分事实与内心投射，不让一个念头自动成为结论",
    ),
    "边界与沟通": (
        "在关系中缺少清楚表达、拒绝和自我保护",
        "以清楚边界和有效沟通代替忍耐、猜测或控制",
    ),
}


DILEMMA_PATTERNS: tuple[tuple[str, re.Pattern[str], str, str], ...] = (
    (
        "外部认可",
        re.compile(
            r"拒绝|被选|选择我|喜欢我|爱我|认可|接纳|看得起|看不起|评价|证明自己|"
            r"依附|寄托|向外.{0,6}(寻找|寻求)|自我价值|价值.{0,8}投射"
        ),
        "依赖他人的接受、认可或选择来确认自己的价值",
        "把他人的反应还原为外部条件，重新建立内在立足点",
    ),
    (
        "结果控制",
        re.compile(r"努力.{0,8}(没|没有|无).{0,6}(结果|用)|必须|一定要|为什么还|成功|失败|结果"),
        "把付出与特定结果绑定，难以接受结果还受其他条件影响",
        "从追逐结果转向辨认仍能改变的原因和条件",
    ),
    (
        "比较羞耻",
        re.compile(r"别人都|只有我|连.{0,12}都|不如|丢脸|没面子|自卑|正常人"),
        "用他人的进度或所谓正常标准给自己定罪",
        "看见比较制造的判决，把一次处境与整个人的价值分开",
    ),
    (
        "反刍过去",
        re.compile(r"放不下|忘不了|走不出|后悔|过去|回忆|一直想|反复想"),
        "反复重演已经发生的事情，使过去持续占据现在",
        "不压制记忆，但把心力逐步交还给当下和新的生活内容",
    ),
    (
        "未来恐惧",
        re.compile(r"担心|害怕|恐惧|焦虑|会不会|万一|将来|未来|怎么办.*以后"),
        "把尚未发生的可能性提前当成现实承受",
        "承认不确定性，只处理当下真实存在的条件",
    ),
    (
        "关系依附",
        re.compile(r"离不开|失去.{0,6}(他|她|对方)|分手|失恋|没人爱|孤独|无依无靠|舍不得"),
        "把生活的完整与安稳过度寄托在一段关系上",
        "珍惜关系但不以关系替代自己的生活根基",
    ),
    (
        "事实投射",
        re.compile(r"是不是|是不是因为|觉得.{0,8}(一定|就是)|怀疑|猜|可能.*不喜欢|不代表"),
        "把感觉和推测直接升级为对自己或他人的事实判断",
        "区分可验证事实、感受与推测，暂缓下结论",
    ),
    (
        "价值冲突",
        re.compile(r"该不该|要不要|选择|决定|两难|纠结|取舍|哪个更"),
        "多个愿望彼此冲突，却想找到没有代价的选择",
        "先排价值轻重，再决定愿意承担哪一种代价",
    ),
    (
        "边界讨好",
        re.compile(r"不敢拒绝|讨好|委屈|忍耐|迁就|欺负|控制我|边界|底线"),
        "把善意、关系或责任误解成必须放弃自己的边界",
        "慈悲与负责不排斥拒绝、离开和保护自己",
    ),
    (
        "愤怒公平",
        re.compile(r"不公平|凭什么|报复|恨|怨|生气|愤怒|原谅不了"),
        "被不公和伤害困住，希望通过对方改变或受罚恢复内心秩序",
        "承认外部责任，同时停止让怨恨继续支配自己的生活",
    ),
    (
        "习惯循环",
        re.compile(r"总是|每次都|控制不住|习惯|反复|一次又一次|很多次"),
        "同一反应长期重复，希望靠一次用力立即终止循环",
        "辨认循环的触发和强化条件，以长期熏习替代临时意志",
    ),
    (
        "意义空缺",
        re.compile(r"意义|空虚|没意思|方向|为什么活|人生目标|不知道要什么"),
        "生活缺少能够承载心力的方向，注意力被痛苦和得失占满",
        "从追问抽象答案转向建立值得长期投入的价值方向",
    ),
)


SITUATION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("求偶或关系建立受挫", re.compile(r"拒绝|追求|表白|相亲|单身|没有对象|找不到对象|放弃我")),
    ("关系结束与失去", re.compile(r"分手|离婚|失恋|不愿娶|舍不得|走不出|缘分已尽")),
    ("伴侣冲突或背叛", re.compile(r"吵架|夫妻|丈夫|妻子|老公|老婆|出轨|背叛|婚姻矛盾")),
    ("家庭期待或控制", re.compile(r"父母|爸爸|妈妈|家人|催婚|婆婆|孩子|孝顺")),
    ("工作表现与职业", re.compile(r"工作|职场|老板|领导|同事|失业|辞职|事业|创业")),
    ("学业考试与成长", re.compile(r"学习|考试|成绩|高考|考研|学校|毕业|论文")),
    ("人际冲突与评价", re.compile(r"朋友|同学|同事|排挤|误解|人际|别人怎么看|评价我")),
    ("疾病与治疗", re.compile(r"生病|疾病|医院|医生|治疗|吃药|停药|手术|抑郁症")),
    ("死亡与哀伤", re.compile(r"去世|死亡|离世|生死|亲人走了|丧亲")),
    ("金钱债务与损失", re.compile(r"钱|债务|欠债|收入|工资|被骗|投资|财产")),
    ("选择与两难", re.compile(r"该不该|要不要|选择|决定|两难|取舍")),
)


@dataclass(frozen=True)
class RetrievalProfile:
    surface_situation: str
    situations: tuple[str, ...]
    dilemmas: tuple[str, ...]
    dilemma_text: str
    pivot_text: str
    core_insight: str

    def embedding_text(self, question: str) -> str:
        return (
            f"具体处境：{self.surface_situation}\n"
            f"心理困局：{self.dilemma_text}\n"
            f"转念方向：{self.pivot_text}\n"
            f"当前表达：{question}\n"
            f"核心洞见：{self.core_insight}"
        )


def _unique(values: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value for value in values if value))


def profile_corpus_item(
    *,
    question: str,
    answer: str,
    primary_topic: str,
    reasoning_moves: tuple[str, ...],
) -> RetrievalProfile:
    dilemma_labels: list[str] = []
    dilemmas: list[str] = []
    pivots: list[str] = []
    combined = f"{question}\n{answer}"
    situations = [label for label, pattern in SITUATION_PATTERNS if pattern.search(question)]
    for label, pattern, dilemma, pivot in DILEMMA_PATTERNS:
        if pattern.search(combined):
            dilemma_labels.append(label)
            dilemmas.append(dilemma)
            pivots.append(pivot)
    for move in reasoning_moves:
        if move in MOVE_PROFILES:
            dilemma, pivot = MOVE_PROFILES[move]
            dilemmas.append(dilemma)
            pivots.append(pivot)
    return RetrievalProfile(
        surface_situation=f"{primary_topic}：{question[:120]}",
        situations=_unique(situations),
        dilemmas=_unique(dilemma_labels),
        dilemma_text="；".join(_unique(dilemmas)) or "当前困扰的内在机制尚不明确",
        pivot_text="；".join(_unique(pivots)) or "从更宽的角度重新理解处境",
        core_insight=answer[:240],
    )


def profile_query(text: str, topics: tuple[str, ...] = ()) -> RetrievalProfile:
    labels: list[str] = []
    dilemmas: list[str] = []
    pivots: list[str] = []
    situations = [label for label, pattern in SITUATION_PATTERNS if pattern.search(text)]
    for label, pattern, dilemma, pivot in DILEMMA_PATTERNS:
        if pattern.search(text):
            labels.append(label)
            dilemmas.append(dilemma)
            pivots.append(pivot)
    topic = "、".join(topics) if topics else "未归类生活处境"
    return RetrievalProfile(
        surface_situation=f"{topic}：{text[-500:]}",
        situations=_unique(situations),
        dilemmas=_unique(labels),
        dilemma_text="；".join(_unique(dilemmas)) or "需要从相似经历中识别内在困局",
        pivot_text="；".join(_unique(pivots)) or "寻找能改变观察位置的核心转念",
        core_insight="寻找与当前心理困局相同、而不只是话题相同的历史回答",
    )
