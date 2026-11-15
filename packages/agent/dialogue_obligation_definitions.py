"""Offline-only 0.1.2 prompt definitions; not a live-validated judge.

Keep the frozen 0.1.0/0.1.1 prompts and results intact. These builders only
prepare messages; they neither call a provider nor reinterpret prior reports.
"""
from packages.agent import dialogue_obligations as base
from packages.agent import dialogue_obligations_quotes as quotes

PROMPT_VERSION = "dialogue-obligations-0.1.2"

RELATION_DEFINITION = (
    "统一定义：受托传话是委托者让转告者把某话传给接收者的消息传递关系。"
    "当面要求对方执行操作、交付物品或遵守安全指令，不等于让对方代为传话。"
    "‘交代’‘嘱托’‘指令传达’不能单独作为受托传话成立的依据；仅引用他人说法也不能证明委托。"
    "允许保意换词，不能靠固定词命中；不猜未给出的身份、第三方或消息传递行为。"
)

REPETITION_DEFINITION = (
    "统一定义：重复可以是同一说话人前后重述相同内容或话语框架，不要求整句逐字一致。"
    "要分别检查主要指令内容、开头铺垫和结尾收束，不能只检查主要指令是否重复。"
    "其他说话人的应答或局部复述不能自动替代同一说话人的重复；须说明谁在哪两处重复什么。"
    "重复出现的观察与重复必须保留的叙事义务是不同判断，后者需要原文依据。"
)


def messages_for_source(context):
    messages = base.messages_for_source(context)
    messages[0]["content"] += RELATION_DEFINITION + REPETITION_DEFINITION + (
        "只存在直接操作指令且无代为传话关系时，delegated_message应为NOT_REQUIRED，"
        "不是说操作内容可以删除；操作内容的保留不由此字段认证。关系证据含混时用UNCERTAIN。"
        "原文明示重复的叙事作用时提取相应义务，不能把所有重述都列为必须保留。"
    )
    return messages


def messages_for_candidate(candidate):
    messages = quotes.messages_for_candidate(candidate)
    messages[0]["content"] += RELATION_DEFINITION + REPETITION_DEFINITION + (
        "对重复框架也使用REPEATED_UTTERANCE，给出同一说话人两个不重叠的实际引文位置，"
        "两段引文允许不同但须各自连续精确出现；不得编造统一改写后的引文。"
        "若含义相近但无法确定是重复，使用UNCERTAIN；不凭相同词语推定叙事义务成立。"
    )
    return messages
