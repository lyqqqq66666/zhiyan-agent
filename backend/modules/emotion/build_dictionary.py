import os

# 定义基础路径
BASE_DIR = "Sentiment_Analysis_Project"
DICT_DIR = os.path.join(BASE_DIR, "dictionaries")
os.makedirs(DICT_DIR, exist_ok=True)

# ==========================================
# 1. 英文全领域情感词典
# ==========================================
en_pos = """
# --- General Positive ---
excellent,2.0
outstanding,2.0
perfect,2.0
good,1.0
better,1.0
best,1.5
success,1.5
win,1.5
gain,1.2
safe,1.5
stable,1.0
trust,1.5
justice,1.5
freedom,1.5
welcome,1.2
support,1.2
praise,1.5

# --- Finance & Economy ---
boom,2.0
bullish,2.0
surge,2.0
profit,1.5
growth,1.5
prosperous,1.5
wealth,1.5
rally,1.5
lucrative,1.5
outperform,1.5
dividend,1.0
skyrocket,2.0
rebound,1.2
appreciate,1.5
rise,1.0
increase,1.0
boost,1.5
recover,1.2

# --- Tech & Innovation ---
breakthrough,2.0
innovative,1.8
advanced,1.5
cutting-edge,1.5
robust,1.5
efficient,1.2
smart,1.2
revolutionary,2.0
secure,1.5
leading,1.5
launch,1.0

# --- Military & Politics ---
victory,2.0
peace,2.0
triumph,2.0
agreement,1.5
cooperation,1.5
alliance,1.5
liberation,1.8
defend,1.2
glory,1.5
sovereignty,1.5
unity,1.5

# --- Health & Society ---
healthy,1.5
cure,2.0
recover,1.5
save,2.0
alive,1.5
rescue,2.0
relief,1.2
fair,1.2
equal,1.2
democracy,1.5
greening,1.5
"""

en_neg = """
# --- Tragic & Death (High Weight) ---
died,3.0
dead,3.0
death,3.0
killed,3.0
passed away,3.0
mourn,2.0
casualty,3.0
victim,2.5
funeral,2.0
obituary,2.5
shot,2.5
shooting,2.5
murder,3.0

# --- General Negative ---
bad,1.0
terrible,2.0
horrible,2.0
worst,2.0
awful,2.0
sad,1.5
pain,1.5
angry,1.5
hate,2.0
disappoint,1.5
fail,1.5
lose,1.5
loss,1.5
harm,1.5
danger,1.5
risk,1.2
threat,1.5
worry,1.0
fear,1.5
panic,1.8
wrong,1.0
error,1.0
ban,1.2

# --- Finance & Economy ---
crash,2.5
collapse,2.5
bearish,2.0
slump,2.0
recession,2.0
deficit,1.5
debt,1.0
bankrupt,2.5
inflation,1.2
unemployment,1.8
poverty,1.8
decline,1.2
plunge,2.0
crisis,2.0
bubble,1.5
drop,1.0
fall,1.0
decrease,1.0

# --- Tech & Innovation ---
bug,1.0
glitch,1.0
vulnerable,1.5
hack,1.8
leak,1.8
obsolete,1.5
defect,1.5
broken,1.5

# --- Military & Politics ---
war,2.0
disaster,2.5
conflict,1.8
attack,1.8
kill,2.5
injury,1.8
destroy,2.0
damage,1.5
sanction,1.5
tension,1.2
enemy,1.5
betray,2.0
corruption,2.0
scandal,2.0
violation,1.8
crime,2.0
illegal,1.8
protest,1.2

# --- Health & Society ---
sick,1.5
ill,1.5
disease,1.8
virus,1.8
infect,1.5
pandemic,2.0
cancer,2.0
suffer,1.8
tragedy,2.0
unfair,1.5
inequality,1.5
discrimination,1.8
pollution,1.5
contamination,1.8
"""

# ==========================================
# 2. 中文全领域情感词典
# ==========================================
zh_pos = """
# --- 通用正面 ---
好,1.0
优秀,1.5
卓越,2.0
完美,2.0
精彩,1.5
开心,1.5
幸福,2.0
满意,1.5
支持,1.2
信心,1.5
信任,1.5
光荣,1.5
正义,1.5
成功,1.5
胜利,1.5
赢,1.5
顺利,1.2
安全,1.5
稳定,1.0
保障,1.2
欢迎,1.2
积极,1.2
首映,1.2
讲述,0.5

# --- 经济金融 (大幅扩充) ---
繁荣,2.0
牛市,2.0
暴涨,2.0
飙升,2.0
盈利,1.5
收益,1.2
增长,1.2
上涨,1.0
上调,1.2
升值,1.5
复苏,1.5
回暖,1.2
利好,1.5
大涨,1.8
涨停,1.8
富裕,1.5
开展,0.5
逆回购,0.5
基点,0.5
规模,0.8
竞争力,1.5
硬实力,1.5

# --- 科技创新 ---
创新,1.8
突破,2.0
领先,1.5
先进,1.5
智能,1.2
高效,1.2
升级,1.2
革命性,2.0
黑科技,1.5
自主研发,1.5
国产化,1.5
里程碑,2.0
强劲,1.5
赋能,1.2

# --- 政治军事 ---
和平,2.0
团结,1.5
合作,1.2
共赢,1.5
签署,1.0
达成,1.2
友好,1.2
解放,1.8
捍卫,1.5
荣耀,1.5
主权,1.5
爱国,1.5
强大,1.5
壮大,1.5
规范,1.0
抵制,1.0
有序,1.0

# --- 医疗民生/环境 ---
健康,1.5
平安,1.5
治愈,2.0
康复,1.5
获救,2.0
幸存,2.0
长寿,1.5
环保,1.2
绿色,1.0
低碳,1.0
公平,1.5
公正,1.5
便民,1.2
惠民,1.2
绿化,1.5
植树,1.2
造林,1.2
森林,1.0
完成,0.8
"""

zh_neg = """
# --- 生命逝去 (特殊高权重) ---
病逝,3.0
逝世,3.0
去世,3.0
辞世,3.0
长辞,3.0
享年,2.5
讣告,3.0
遇难,3.0
身亡,3.0
牺牲,2.5
悼念,1.5
沉痛,2.0
哀悼,2.0
安息,1.5
射击,2.0
枪击,2.5

# --- 通用负面 ---
坏,1.0
差,1.0
糟糕,1.5
恶劣,2.0
恐怖,2.0
难过,1.5
痛苦,1.8
愤怒,1.8
讨厌,1.5
恨,2.0
失望,1.5
失败,1.5
输,1.5
惨败,2.0
伤害,1.5
危险,1.5
风险,1.2
威胁,1.5
担忧,1.0
恐惧,1.8
恐慌,2.0
错误,1.0
失误,1.0
否决,1.2
不信任,1.5
警告,1.2
敦促,0.8
离开,0.8

# --- 经济金融 ---
崩盘,2.5
暴跌,2.0
熊市,2.0
腰斩,2.0
亏损,1.5
赔钱,1.5
破产,2.5
倒闭,2.0
萧条,2.0
衰退,1.8
赤字,1.2
债务,1.2
通胀,1.0
失业,1.8
裁员,1.5
贫困,1.8
下跌,1.0
疲软,1.2
危机,2.0
泡沫,1.5
下调,1.0
贬值,1.2

# --- 科技创新 ---
漏洞,1.2
故障,1.2
缺陷,1.5
落后,1.5
过时,1.2
卡脖子,1.8
封锁,1.8
泄露,1.8
黑客,1.5
攻击,1.5
瘫痪,2.0
失效,1.5

# --- 政治军事 ---
战争,2.0
灾难,2.5
冲突,1.8
打仗,1.8
死亡,2.5
死,2.5
亡,2.5
伤亡,2.5
受伤,1.5
毁,2.0
破坏,1.5
制裁,1.5
紧张,1.2
敌人,1.5
背叛,2.0
贪污,2.0
腐败,2.0
丑闻,2.0
违法,1.8
犯罪,2.0
坐牢,1.5
被查,2.0
反腐,1.0

# --- 医疗民生 ---
生病,1.2
疾病,1.5
病毒,1.8
感染,1.5
疫情,1.5
癌症,2.0
恶化,1.8
痛苦,1.5
受罪,1.5
惨剧,2.0
受害者,1.8
不公,1.5
歧视,1.8
污染,1.5
雾霾,1.2
有毒,1.8
"""

def write_dict(filename, data):
    path = os.path.join(DICT_DIR, filename)
    clean_lines = [line.strip() for line in data.split('\n') if line.strip() and not line.strip().startswith('#')]
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(clean_lines))
    print(f"已生成增强版词典: {path} (包含 {len(clean_lines)} 个词条)")

if __name__ == "__main__":
    write_dict("en_pos.txt", en_pos)
    write_dict("en_neg.txt", en_neg)
    write_dict("zh_pos.txt", zh_pos)
    write_dict("zh_neg.txt", zh_neg)