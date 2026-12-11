from one_dragon.utils.i18_utils import get_default_lang, gt


EN_TEXT = {
    '拍卖大亨设置': 'Auction Advisor settings',
    '基础与匹配': 'General settings',
    '自动操作': 'Automatic controls',
    '开启后会自动点击游戏控件，关闭后只给建议。': 'Turn on to control the game automatically. Turn off for advice only.',
    '使用角色': 'Play as',
    '自动模式推荐叶瞬光。': 'Auto selects Ye Shunguang.',
    '自动（推荐叶瞬光）': 'Auto (Ye Shunguang)',
    '拍卖场次': 'Auction room',
    '跟随当前高亮卡，也可以指定一个场次。': 'Use the highlighted room or choose a specific one.',
    '跟随大厅': 'Use lobby selection',
    '大众场': 'Standard',
    '新贵场': 'Elite',
    '富豪场': 'High Roller',
    '妮可': 'Nicole',
    '雅': 'Miyabi',
    '艾莲': 'Ellen',
    '薇薇安': 'Vivian',
    '叶瞬光': 'Ye Shunguang',
    '赛维里安': 'Saevrian',
    '佩洛伊斯': 'Peloys',
    '蕾米埃尔': 'Remiel',
    '挽昼': 'Velina',
    '卡芙卡': 'Kafka',
    '菲欧妮': 'Fionie',
    '南宫羽': 'Nangong Yu',
    '中拍后保留珍贵物品': 'Keep valuables after winning',
    '在带出界面选中带钻石角标的物品。': 'Select items marked with a diamond on the loot screen.',
    '中拍后保留房卡': 'Keep keycards after winning',
    '在带出界面选中带门禁卡角标的物品。': 'Select items marked with a keycard on the loot screen.',
    '匹配拒绝条件': 'Match rejection rules',
    '按角色人数拒绝匹配': 'Reject by character count',
    '统计四个席位（含自己）。任一条件满足就拒绝并重新匹配。':
        'Includes your seat. Decline and queue again when any rule matches.',
    '添加条件': 'Add rule',
    '删除条件': 'Remove rule',
    '角色': 'Character',
    '最低人数': 'Minimum count',
    '人数 ≥': 'Count ≥',
    '拒绝匹配': 'Decline match',
    '等待识别匹配角色': 'Checking matched characters',
    '选中房卡': 'Select keycard',
    '选中钻石角标藏品': 'Select diamond-marked item',
    '按设置选择要带出的物品。': 'Select loot according to your settings.',
    '决策引擎': 'Decision engine',
    '决策模式': 'Decision mode',
    '躺平': 'Passive',
    '混合模型（全链路 RL）': 'Hybrid model (end-to-end RL)',
    '混合模型使用离线策略购买、竞拍线索和终拍。躺平跳过买卡与出价。重新启动拍卖助手后生效。':
        'Hybrid uses an offline policy. Passive skips purchases and bids. Restart to apply.',
    '线索阶段（第 1～4 回合）': 'Clues (rounds 1–4)',
    '终拍阶段': 'Final auction',
    '终拍出价策略': 'Final bidding strategy',
    '逐步加价': 'Raise gradually',
    '上限一口价': 'Bid the cap once',
    'RL 动态博弈（Step 5）': 'Dynamic RL (Step 5)',
    '逐步加价从最低合法价起报。上限一口价直报上限。RL 动态博弈按离线模型选择出价时机和金额。':
        'Gradual starts at the lowest valid bid. Bid the cap once goes straight to the cap. Dynamic RL uses the offline model to time and size bids.',
    '运行终止条件': 'Run limits',
    '自动对局数': 'Match limit',
    '只统计已结算的对局。0 表示持续运行，直到手动停止。': 'Count settled matches only. Enter 0 to run indefinitely.',
    '{venue} · 单条线索出价上限': '{venue} · Per-clue cap',
    '混合模型购买或竞拍单条线索的硬上限。留空按模型计算，填 0 仅免费。':
        'Blank uses the model cap. Enter 0 for free clues only.',
    '留空按模型计算，例如 {amount}': 'e.g. {amount}',
    '保存': 'Save',
    '上限无效': 'Invalid limit',
    '请输入非负整数（如 8000），或留空表示不设硬上限。': 'Enter a non-negative integer, such as 8000, or leave blank.',
    '保存失败': 'Save failed',
    '拍卖助手设置文件无法写入。': 'Could not write the Auction Advisor settings file.',
    '已保存': 'Saved',
    '{venue}的单条线索出价上限已清除。重新启动拍卖助手后生效。':
        '{venue} per-clue cap cleared. Restart Auction Advisor to apply.',
    '{venue}的单条线索出价上限为 {amount:,}。重新启动拍卖助手后生效。':
        '{venue} per-clue cap set to {amount:,}. Restart Auction Advisor to apply.',
    '累计最大亏损量': 'Maximum total loss',
    '本次运行累计个人净亏损大于等于该数值时，返回大厅后自动停止。留空或填 0 表示不限制。':
        'Stop upon returning to the lobby if total net loss reaches this amount. Leave blank or enter 0 for no limit.',
    '0 或留空表示不限，例如 2000000': '0 or blank means no limit (e.g. 2000000)',
    '请输入非负整数（如 2000000），0 或留空表示不限制。':
        'Enter a non-negative integer, such as 2000000. Enter 0 or leave blank for no limit.',
    '累计最大亏损量已清除（不限制）。重新启动拍卖助手后生效。':
        'Total loss limit cleared. Restart Auction Advisor to apply.',
    '累计最大亏损量设为 {amount:,}。重新启动拍卖助手后生效。':
        'Total loss limit set to {amount:,}. Restart Auction Advisor to apply.',
}


def ui(text: str) -> str:
    translated = gt(text)
    if translated == text and get_default_lang() == 'en':
        return EN_TEXT.get(text, text)
    return translated
