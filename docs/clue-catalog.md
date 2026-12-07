# 拍卖大亨已见线索卡清单与覆盖报告

> 由 `scripts/extract_clue_catalog.py` 从历史对局自动提取。同一种效果归为一个类型，抽取数量、指定品质、指定品类、指定占格数等参数保留为不同变体；每条记录均追溯到实战文案与截图。

## 覆盖总览

- **扫描对局数**：181
- **独立卡位出现总次数（多帧合并后）**：1983
- **线索类型数**：42
- **线索变体数**：113（已确认 113，待复核 0）
- **复核队列条目数**：50（详情见 `clue-catalog-review.json`）

### 按场次覆盖

| 场次 | 对局数 | 类型数 | 变体数 | 购买卡次 | 竞拍卡次 | 公示次数 | 待复核条目 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 大众场 | 20 | 30 | 72 | 96 | 84 | 29 | 6 |
| 新贵场 | 145 | 40 | 110 | 795 | 621 | 211 | 42 |
| 富豪场 | 14 | 31 | 78 | 69 | 51 | 17 | 1 |
| 未知 | 2 | 9 | 10 | 6 | 3 | 1 | 1 |

### 按阶段覆盖

| 阶段 | 独立出现次数 | 类型数 | 变体数 | 待复核条目 |
| --- | ---: | ---: | ---: | ---: |
| `CLUE_PURCHASE` | 966 | 40 | 105 | 1 |
| `CLUE_AUCTION` | 759 | 39 | 104 | 49 |
| `PUBLIC_CLUE` | 258 | 28 | 75 | 0 |

## 一、盘面揭示类线索

### 显示所有藏品的轮廓

类型 ID: `reveal_all_outline` · 范围: `all` · 揭示: `outline` · 图标: `outline_cube` · 总计 1 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_all_outline__default` | 显示所有藏品的轮廓。 | 6★ | 1（1局） | 富豪场(买:6,000) | `confirmed` | [20261206-162442/0006.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-162442-627fd8c12d0d43ee969967599a46c19d/0006.webp) |

### 显示所有藏品的品质

类型 ID: `reveal_all_quality` · 范围: `all` · 揭示: `quality` · 图标: `diamond` · 总计 1 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_all_quality__default` | 显示所有藏品的品质。 | 6★ | 1（1局） | 未知(起拍:3,000) | `confirmed` | [20261206-160034/0039.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-160034-c7eda03c3b93481cbbef6338046c0db0/0039.webp) |

### 显示指定品类藏品的轮廓

类型 ID: `reveal_category_outline` · 范围: `category` · 筛选: `category` · 揭示: `outline` · 图标: `outline_cube` · 总计 134 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_category_outline__cat_apparel` | 显示服饰日用类藏品的轮廓。 | 3★ | 26（26局） | 大众场(起拍:700, 公示×1)；新贵场(买:3,000, 起拍:1,800, 公示×3)；富豪场(买:6,000, 起拍:3,000) | `confirmed` | [20261204-070536/0018.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-070536-bd6b2608c4254f34b7f7e05ea6faf766/0018.webp) |
| `reveal_category_outline__cat_collectible` | 显示收藏纪念类藏品的轮廓。 | 5★ | 13（13局） | 新贵场(买:3,000, 起拍:2,600, 公示×1)；富豪场(买:6,000, 起拍未证实(见竞价:10,000)) | `confirmed` | [20261206-055420/0041.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-055420-579552d5779145de80c25a674716c9a1/0041.webp) |
| `reveal_category_outline__cat_industrial` | 显示工业物资藏品的轮廓。 | 3★ | 25（25局） | 大众场(买:1,000, 起拍:700, 公示×1)；新贵场(买:3,000, 起拍:1,800, 公示×4)；富豪场(公示×1) | `confirmed` | [20261204-081936/0015.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081936-c2a7dbebc60d4e229fd4c484af85650a/0015.webp) |
| `reveal_category_outline__cat_jewelry` | 显示珠宝饰品类藏品的轮廓。 | 4★ | 25（25局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,200, 公示×1)；富豪场(买:6,000, 起拍:4,000) | `confirmed` | [20261204-071949/0265.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-071949-940c988dfada40448d0131ce3e4b43fe/0265.webp) |
| `reveal_category_outline__cat_media` | 显示音像文件类藏品的轮廓。 | 3★ | 21（21局） | 新贵场(买:3,000, 起拍:1,800, 公示×3)；富豪场(买:6,000, 公示×1) | `confirmed` | [20261204-071949/0107.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-071949-940c988dfada40448d0131ce3e4b43fe/0107.webp) |
| `reveal_category_outline__cat_tactical` | 显示战术装备类藏品的轮廓。 | 3★ | 24（24局） | 大众场(起拍:700, 公示×1)；新贵场(买:3,000, 起拍:1,800, 公示×5) | `confirmed` | [20261204-081724/0103.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081724-9e1299e6a60f405b83dd24645d47eaec/0103.webp) |

### 随机显示最高品质藏品的完整信息

类型 ID: `reveal_highest_quality_item_full_info` · 范围: `extreme_item` · 筛选: `highest_quality` · 揭示: `full_info` · 图标: `magnifier` · 总计 10 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_highest_quality_item_full_info__count_1` | 随机显示1件最高品质的藏品的完整信息。 | 6★ | 10（10局） | 新贵场(买:3,000, 起拍:3,000)；富豪场(买:6,000) | `confirmed` | [20261204-072838/0096.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-072838-844215e18e324f63b6fceb36d332c018/0096.webp) |

### 随机显示最高品质藏品的轮廓

类型 ID: `reveal_highest_quality_item_outline` · 范围: `extreme_item` · 筛选: `highest_quality` · 揭示: `outline` · 图标: `outline_cube` · 总计 30 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_highest_quality_item_outline__count_1` | 随机显示1件最高品质藏品的轮廓。 | 4★ | 30（30局） | 大众场(买:1,000, 起拍未证实(见竞价:1,600))；新贵场(买:3,000, 起拍:2,200, 公示×1)；富豪场(起拍:4,000) | `confirmed` | [20261204-071949/0107.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-071949-940c988dfada40448d0131ce3e4b43fe/0107.webp) |

### 随机显示最高价值藏品的品类

类型 ID: `reveal_highest_value_item_category` · 范围: `extreme_item` · 筛选: `highest_value` · 揭示: `category` · 图标: `diamond` · 总计 5 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_highest_value_item_category__count_1` | 随机显示1件最高价值藏品的品类。 | 4★ | 5（5局） | 新贵场(起拍:2,200, 公示×1)；富豪场(买:6,000) | `confirmed` | [20261206-154144/0024.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-154144-42c0c47f63c741f7b45927d6322f9c62/0024.webp) |

### 随机显示最高价值藏品的完整信息

类型 ID: `reveal_highest_value_item_full_info` · 范围: `extreme_item` · 筛选: `highest_value` · 揭示: `full_info` · 图标: `magnifier` · 总计 1 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_highest_value_item_full_info__count_1` | 随机显示1件最高价值的藏品的完整信息。 | 6★ | 1（1局） | 新贵场(起拍:3,000) | `confirmed` | [20261204-090150/0060.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-090150-fb713d26116e4119b107916a692a98ff/0060.webp) |

### 随机显示最高价值藏品的轮廓

类型 ID: `reveal_highest_value_item_outline` · 范围: `extreme_item` · 筛选: `highest_value` · 揭示: `outline` · 图标: `outline_cube` · 总计 5 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_highest_value_item_outline__count_1` | 随机显示1件最高价值藏品的轮廓。 | 4★ | 5（5局） | 大众场(起拍:800)；新贵场(买:3,000, 起拍:2,200) | `confirmed` | [20261206-050513/0006.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-050513-1bb501e1098f45bebcdb81158a2a5666/0006.webp) |

### 随机显示最高价值藏品的轮廓、品质和品类

类型 ID: `reveal_highest_value_item_outline_quality_category` · 范围: `extreme_item` · 筛选: `highest_value` · 揭示: `outline, quality, category` · 图标: `magnifier` · 总计 2 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_highest_value_item_outline_quality_category__count_1` | 随机显示1件最高价值藏品的轮廓、品质和品类。 | 6★ | 2（2局） | 新贵场(买:3,000)；未知(买:3,000) | `confirmed` | [20261204-073143/0082.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073143-c460ca46ae2e4d32b8a2a948f147ad7a/0082.webp) |

### 随机显示最高价值藏品的品质和轮廓

类型 ID: `reveal_highest_value_item_quality_outline` · 范围: `extreme_item` · 筛选: `highest_value` · 揭示: `outline, quality` · 图标: `magnifier` · 总计 4 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_highest_value_item_quality_outline__count_1` | 随机显示1件最高价值藏品的品质和轮廓。 | 5★ | 4（4局） | 新贵场(买:3,000, 起拍:2,600) | `confirmed` | [20261206-074842/0008.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-074842-9a4b1e2e712544a09ffb4a456473d9c9/0008.webp) |

### 随机显示占格最多藏品的品类

类型 ID: `reveal_max_cells_item_category` · 范围: `extreme_item` · 筛选: `max_cells` · 揭示: `category` · 图标: `diamond` · 总计 18 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_max_cells_item_category__count_1` | 随机显示1件占格最多藏品的品类。 | 2★ | 18（18局） | 大众场(买:1,000, 起拍:600)；新贵场(买:3,000, 起拍:1,400)；富豪场(起拍:2,000) | `confirmed` | [20261204-073626/0107.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073626-976230fbcff94057a9f3d5e590a11b50/0107.webp) |

### 随机显示占格最多藏品的完整信息

类型 ID: `reveal_max_cells_item_full_info` · 范围: `extreme_item` · 筛选: `max_cells` · 揭示: `full_info` · 图标: `magnifier` · 总计 23 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_max_cells_item_full_info__count_1` | 随机显示1件占格最多的藏品的完整信息。 | 4★ | 23（22局） | 大众场(买:1,000, 起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×4)；富豪场(起拍:4,000) | `confirmed` | [20261204-070536/0210.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-070536-bd6b2608c4254f34b7f7e05ea6faf766/0210.webp) |

### 随机显示占格最多藏品的轮廓

类型 ID: `reveal_max_cells_item_outline` · 范围: `extreme_item` · 筛选: `max_cells` · 揭示: `outline` · 图标: `outline_cube` · 总计 17 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_max_cells_item_outline__count_1` | 随机显示1件占格最多藏品的轮廓。 | 2★ | 17（17局） | 大众场(起拍:600)；新贵场(买:3,000, 起拍:1,400, 公示×2)；未知(起拍:1,400) | `confirmed` | [20261204-081037/0019.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081037-52b7af80378b4e6f9495871e6f7b2b52/0019.webp) |

### 随机显示占格最多藏品的轮廓和品类

类型 ID: `reveal_max_cells_item_outline_category` · 范围: `extreme_item` · 筛选: `max_cells` · 揭示: `outline, category` · 图标: `outline_cube` · 总计 8 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_max_cells_item_outline_category__count_1` | 随机显示1件占格最多藏品的轮廓和品类。 | 3★ | 8（8局） | 大众场(起拍:700)；新贵场(买:3,000, 起拍:1,800)；未知(起拍:1,800) | `confirmed` | [20261204-084233/0019.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-084233-c6a321e7d0464bdaac12a1a41c4b0b71/0019.webp) |

### 随机显示占格最多藏品的轮廓、品质和品类

类型 ID: `reveal_max_cells_item_outline_quality_category` · 范围: `extreme_item` · 筛选: `max_cells` · 揭示: `outline, quality, category` · 图标: `magnifier` · 总计 12 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_max_cells_item_outline_quality_category__count_1` | 随机显示1件占格最多藏品的轮廓、品质和品类。 | 4★ | 12（12局） | 新贵场(买:3,000, 起拍:2,200)；富豪场(起拍:4,000) | `confirmed` | [20261204-071949/0036.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-071949-940c988dfada40448d0131ce3e4b43fe/0036.webp) |

### 随机显示占格最多藏品的品质

类型 ID: `reveal_max_cells_item_quality` · 范围: `extreme_item` · 筛选: `max_cells` · 揭示: `quality` · 图标: `diamond` · 总计 10 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_max_cells_item_quality__count_1` | 随机显示1件占格最多藏品的品质。 | 3★ | 10（10局） | 大众场(起拍:700)；新贵场(买:3,000, 起拍:1,800) | `confirmed` | [20261206-065436/0010.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-065436-c8051d1e620b46a5b9d3b5db1ba79e81/0010.webp) |

### 随机显示占格最多藏品的品质和品类

类型 ID: `reveal_max_cells_item_quality_category` · 范围: `extreme_item` · 筛选: `max_cells` · 揭示: `quality, category` · 图标: `diamond` · 总计 13 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_max_cells_item_quality_category__count_1` | 随机显示1件占格最多藏品的品质和品类。 | 3★ | 13（13局） | 新贵场(买:3,000, 起拍:1,800, 公示×1)；富豪场(买:6,000) | `confirmed` | [20261206-055201/0031.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-055201-d3a4636118744d1ea29921b3f574bd41/0031.webp) |

### 随机显示占格最多藏品的品质和轮廓

类型 ID: `reveal_max_cells_item_quality_outline` · 范围: `extreme_item` · 筛选: `max_cells` · 揭示: `outline, quality` · 图标: `magnifier` · 总计 12 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_max_cells_item_quality_outline__count_1` | 随机显示1件占格最多藏品的品质和轮廓。 | 3★ | 12（12局） | 大众场(起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×1) | `confirmed` | [20261204-085404/0018.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-085404-875f7a6201b04c2cabca6361e190c872/0018.webp) |

### 随机选择品类并显示全部藏品的完整信息

类型 ID: `reveal_random_categories_full_info` · 范围: `random_categories` · 揭示: `full_info` · 图标: `magnifier` · 总计 11 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_categories_full_info__category_count_1` | 随机选择1种品类，显示该品类的所有藏品的完整信息。 | 5★ | 11（11局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,600, 公示×1)；富豪场(买:6,000, 起拍:5,000) | `confirmed` | [20261204-084602/0102.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-084602-455c130a0c0c460ba56b64c061c38a7d/0102.webp) |

### 随机选择品类并显示全部藏品的品质

类型 ID: `reveal_random_categories_quality` · 范围: `random_categories` · 揭示: `quality` · 图标: `diamond` · 总计 47 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_categories_quality__category_count_1` | 随机选择1种品类，显示所选品类全部藏品的品质。 | 3★ | 28（28局） | 大众场(买:1,000, 起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×4)；富豪场(买:6,000)；未知(公示×1) | `confirmed` | [20261204-083714/0124.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-083714-ebce7a2d1aa348468ca1cd047607c40e/0124.webp) |
| `reveal_random_categories_quality__category_count_2` | 随机选择2种品类，显示所选品类全部藏品的品质。 | 4★ | 19（19局） | 大众场(买:1,000, 起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×1)；富豪场(公示×1) | `confirmed` | [20261206-071548/0006.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-071548-3496f6dcf8ae464c82d603ab6da674b4/0006.webp) |

### 随机显示藏品的品类

类型 ID: `reveal_random_items_category` · 范围: `random_items` · 揭示: `category` · 图标: `diamond` · 总计 230 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_items_category__count_1` | 随机显示1件藏品的品类。 | 1★ | 54（54局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:1,000, 公示×3)；富豪场(买:6,000) | `confirmed` | [20261204-073626/0017.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073626-976230fbcff94057a9f3d5e590a11b50/0017.webp) |
| `reveal_random_items_category__count_2` | 随机显示2件藏品的品类。 | 2★ | 42（42局） | 大众场(买:1,000, 起拍:600)；新贵场(买:3,000, 起拍:1,400, 公示×3)；富豪场(买:6,000) | `confirmed` | [20261204-071949/0265.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-071949-940c988dfada40448d0131ce3e4b43fe/0265.webp) |
| `reveal_random_items_category__count_3` | 随机显示3件藏品的品类。 | 2★ | 45（45局） | 大众场(买:1,000, 起拍:600, 公示×2)；新贵场(买:3,000, 起拍:1,400, 公示×4)；富豪场(买:6,000, 起拍:2,000)；未知(买:3,000) | `confirmed` | [20261204-081037/0255.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081037-52b7af80378b4e6f9495871e6f7b2b52/0255.webp) |
| `reveal_random_items_category__count_4` | 随机显示4件藏品的品类。 | 3★ | 31（30局） | 大众场(买:1,000, 公示×1)；新贵场(买:3,000, 起拍:1,800, 公示×3)；富豪场(买:6,000, 起拍:3,000) | `confirmed` | [20261204-071949/0036.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-071949-940c988dfada40448d0131ce3e4b43fe/0036.webp) |
| `reveal_random_items_category__count_5` | 随机显示5件藏品的品类。 | 3★ | 37（37局） | 大众场(起拍:700, 公示×2)；新贵场(买:3,000, 起拍:1,800, 公示×3)；富豪场(公示×1)；未知(买:3,000) | `confirmed` | [20261204-071949/0168.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-071949-940c988dfada40448d0131ce3e4b43fe/0168.webp) |
| `reveal_random_items_category__count_6` | 随机显示6件藏品的品类。 | 4★ | 21（21局） | 大众场(买:1,000, 起拍未证实(见竞价:1,600))；新贵场(买:3,000, 起拍:2,200, 公示×2)；富豪场(起拍:4,000) | `confirmed` | [20261204-070536/0152.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-070536-bd6b2608c4254f34b7f7e05ea6faf766/0152.webp) |

### 随机显示藏品的完整信息

类型 ID: `reveal_random_items_full_info` · 范围: `random_items` · 揭示: `full_info` · 图标: `magnifier` · 总计 69 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_items_full_info__count_1` | 随机显示1件藏品的完整信息。 | 3★ | 29（29局） | 大众场(买:1,000, 起拍:700, 公示×3)；新贵场(买:3,000, 起拍:1,800, 公示×3)；富豪场(买:6,000) | `confirmed` | [20261204-080350/0021.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-080350-804ef1fa379a45fab3a8bb796d33a5b1/0021.webp) |
| `reveal_random_items_full_info__count_2` | 随机显示2件藏品的完整信息。 | 4★ | 22（22局） | 大众场(起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×2)；富豪场(起拍:4,000, 公示×1) | `confirmed` | [20261204-073626/0213.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073626-976230fbcff94057a9f3d5e590a11b50/0213.webp) |
| `reveal_random_items_full_info__count_3` | 随机显示3件藏品的完整信息。 | 5★ | 10（10局） | 新贵场(买:3,000, 起拍:2,600) | `confirmed` | [20261204-083441/0090.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-083441-f2654e3c57a14fc4bb390a9fa8b0c46c/0090.webp) |
| `reveal_random_items_full_info__count_4` | 随机显示4件藏品的完整信息。 | 6★ | 2（2局） | 新贵场(买:3,000) | `confirmed` | [20261204-115915/0229.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-115915-8c3ac085bdd64c2a97dbfdd04eee12cf/0229.webp) |
| `reveal_random_items_full_info__count_5` | 随机显示5件藏品的完整信息。 | 6★ | 2（2局） | 新贵场(起拍:3,000)；富豪场(起拍:6,000) | `confirmed` | [20261206-071821/0236.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-071821-a302431cfcb0489b8b6f7e474fe484a1/0236.webp) |
| `reveal_random_items_full_info__count_6` | 随机显示6件藏品的完整信息。 | 6★ | 4（4局） | 大众场(起拍:1,000)；新贵场(起拍:3,000)；富豪场(买:6,000) | `confirmed` | [20261206-154910/0010.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-154910-74fd51a925aa4d44a68cc17f0dc12b08/0010.webp) |

### 随机显示藏品的轮廓

类型 ID: `reveal_random_items_outline` · 范围: `random_items` · 揭示: `outline` · 图标: `outline_cube` · 总计 157 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_items_outline__count_1` | 随机显示1件藏品的轮廓。 | 1★ | 63（63局） | 大众场(买:1,000, 公示×1)；新贵场(买:3,000, 起拍:1,000, 公示×7)；富豪场(买:6,000)；未知(买:3,000) | `confirmed` | [20261204-070536/0152.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-070536-bd6b2608c4254f34b7f7e05ea6faf766/0152.webp) |
| `reveal_random_items_outline__count_2` | 随机显示2件藏品的轮廓。 | 2★ | 36（36局） | 大众场(起拍:600, 公示×2)；新贵场(买:3,000, 起拍:1,400, 公示×3)；富豪场(买:6,000) | `confirmed` | [20261204-070536/0210.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-070536-bd6b2608c4254f34b7f7e05ea6faf766/0210.webp) |
| `reveal_random_items_outline__count_3` | 随机显示3件藏品的轮廓。 | 3★ | 24（24局） | 大众场(买:1,000, 起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×3) | `confirmed` | [20261204-083714/0124.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-083714-ebce7a2d1aa348468ca1cd047607c40e/0124.webp) |
| `reveal_random_items_outline__count_4` | 随机显示4件藏品的轮廓。 | 4★ | 16（16局） | 大众场(起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×3)；富豪场(起拍:4,000) | `confirmed` | [20261204-085027/0019.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-085027-4ec4b1c4a59a40f99beaaf49a3d08929/0019.webp) |
| `reveal_random_items_outline__count_5` | 随机显示5件藏品的轮廓。 | 5★ | 9（9局） | 新贵场(买:3,000, 起拍:2,600)；富豪场(起拍:5,000) | `confirmed` | [20261204-080549/0039.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-080549-d940daa395f947a0a065caf68ec8ae1a/0039.webp) |
| `reveal_random_items_outline__count_6` | 随机显示6件藏品的轮廓。 | 5★ | 9（9局） | 大众场(起拍:900, 公示×1)；新贵场(买:3,000, 起拍:2,600, 公示×1)；富豪场(买:6,000) | `confirmed` | [20261204-110628/0276.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-110628-299f4ac235e640be8c921ce5c212cc1a/0276.webp) |

### 随机显示藏品的轮廓和品类

类型 ID: `reveal_random_items_outline_category` · 范围: `random_items` · 揭示: `outline, category` · 图标: `outline_cube` · 总计 125 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_items_outline_category__count_1` | 随机显示1件藏品的轮廓和品类。 | 2★ | 34（34局） | 大众场(买:1,000, 起拍:600, 公示×1)；新贵场(买:3,000, 起拍:1,400, 公示×4)；富豪场(买:6,000, 公示×1) | `confirmed` | [20261204-072838/0030.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-072838-844215e18e324f63b6fceb36d332c018/0030.webp) |
| `reveal_random_items_outline_category__count_2` | 随机显示2件藏品的轮廓和品类。 | 3★ | 33（33局） | 大众场(买:1,000, 起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×1)；富豪场(买:6,000) | `confirmed` | [20261204-081724/0103.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081724-9e1299e6a60f405b83dd24645d47eaec/0103.webp) |
| `reveal_random_items_outline_category__count_3` | 随机显示3件藏品的轮廓和品类。 | 4★ | 27（27局） | 大众场(买:1,000, 起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×5)；富豪场(公示×1) | `confirmed` | [20261204-070536/0093.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-070536-bd6b2608c4254f34b7f7e05ea6faf766/0093.webp) |
| `reveal_random_items_outline_category__count_4` | 随机显示4件藏品的轮廓和品类。 | 4★ | 17（17局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,200) | `confirmed` | [20261204-071949/0107.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-071949-940c988dfada40448d0131ce3e4b43fe/0107.webp) |
| `reveal_random_items_outline_category__count_5` | 随机显示5件藏品的轮廓和品类。 | 5★ | 7（7局） | 新贵场(买:3,000, 起拍:2,600, 公示×1)；富豪场(买:6,000) | `confirmed` | [20261204-090150/0151.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-090150-fb713d26116e4119b107916a692a98ff/0151.webp) |
| `reveal_random_items_outline_category__count_6` | 随机显示6件藏品的轮廓和品类。 | 6★ | 7（7局） | 大众场(起拍未证实(见竞价:2,000))；新贵场(买:3,000, 起拍:3,000) | `confirmed` | [20261204-082702/0167.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-082702-f66332274b924eb18fc261bf3ee3f7d5/0167.webp) |

### 随机显示藏品的轮廓、品质和品类

类型 ID: `reveal_random_items_outline_quality_category` · 范围: `random_items` · 揭示: `outline, quality, category` · 图标: `magnifier` · 总计 65 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_items_outline_quality_category__count_1` | 随机显示1件藏品的轮廓、品质和品类。 | 3★ | 32（32局） | 大众场(起拍:700, 公示×1)；新贵场(买:3,000, 起拍:1,800, 公示×1)；富豪场(买:6,000) | `confirmed` | [20261204-073626/0109.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073626-976230fbcff94057a9f3d5e590a11b50/0109.webp) |
| `reveal_random_items_outline_quality_category__count_2` | 随机显示2件藏品的轮廓、品质和品类。 | 4★ | 20（19局） | 大众场(起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×3)；富豪场(买:6,000, 起拍:4,000) | `confirmed` | [20261204-080201/0032.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-080201-708309030cb14b0d9dce5b8c53c107e6/0032.webp) |
| `reveal_random_items_outline_quality_category__count_3` | 随机显示3件藏品的轮廓、品质和品类。 | 5★ | 10（10局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,600) | `confirmed` | [20261204-090150/0080.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-090150-fb713d26116e4119b107916a692a98ff/0080.webp) |
| `reveal_random_items_outline_quality_category__count_4` | 随机显示4件藏品的轮廓、品质和品类。 | 6★ | 1（1局） | 新贵场(买:3,000) | `confirmed` | [20261204-085404/0378.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-085404-875f7a6201b04c2cabca6361e190c872/0378.webp) |
| `reveal_random_items_outline_quality_category__count_5` | 随机显示5件藏品的轮廓、品质和品类。 | 6★ | 2（2局） | 新贵场(买:3,000, 起拍:3,000) | `confirmed` | [20261204-115915/0229.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-115915-8c3ac085bdd64c2a97dbfdd04eee12cf/0229.webp) |

### 随机显示藏品的品质

类型 ID: `reveal_random_items_quality` · 范围: `random_items` · 揭示: `quality` · 图标: `diamond` · 总计 124 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_items_quality__count_1` | 随机显示1件藏品的品质。 | 2★ | 41（41局） | 大众场(买:1,000, 起拍:600)；新贵场(买:3,000, 起拍:1,400, 公示×4)；富豪场(买:6,000) | `confirmed` | [20261204-070536/0152.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-070536-bd6b2608c4254f34b7f7e05ea6faf766/0152.webp) |
| `reveal_random_items_quality__count_2` | 随机显示2件藏品的品质。 | 3★ | 34（34局） | 大众场(买:1,000, 起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×7)；富豪场(买:6,000, 起拍:3,000, 公示×1) | `confirmed` | [20261204-070536/0210.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-070536-bd6b2608c4254f34b7f7e05ea6faf766/0210.webp) |
| `reveal_random_items_quality__count_3` | 随机显示3件藏品的品质。 | 4★ | 21（21局） | 大众场(买:1,000, 起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×3)；富豪场(买:6,000) | `confirmed` | [20261204-072838/0030.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-072838-844215e18e324f63b6fceb36d332c018/0030.webp) |
| `reveal_random_items_quality__count_4` | 随机显示4件藏品的品质。 | 5★ | 12（12局） | 大众场(买:1,000, 起拍:900)；新贵场(买:3,000, 起拍:2,600, 公示×4)；富豪场(起拍:5,000) | `confirmed` | [20261204-110628/0023.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-110628-299f4ac235e640be8c921ce5c212cc1a/0023.webp) |
| `reveal_random_items_quality__count_5` | 随机显示5件藏品的品质。 | 5★ | 11（11局） | 新贵场(买:3,000, 起拍:2,600) | `confirmed` | [20261204-073143/0161.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073143-c460ca46ae2e4d32b8a2a948f147ad7a/0161.webp) |
| `reveal_random_items_quality__count_6` | 随机显示6件藏品的品质。 | 6★ | 5（5局） | 新贵场(买:3,000, 起拍:3,000) | `confirmed` | [20261204-072838/0096.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-072838-844215e18e324f63b6fceb36d332c018/0096.webp) |

### 随机显示藏品的品质和品类

类型 ID: `reveal_random_items_quality_category` · 范围: `random_items` · 揭示: `quality, category` · 图标: `diamond` · 总计 100 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_items_quality_category__count_1` | 随机显示1件藏品的品质和品类。 | 3★ | 34（33局） | 大众场(买:1,000, 公示×2)；新贵场(买:3,000, 起拍:1,800, 公示×4)；富豪场(买:6,000) | `confirmed` | [20261204-081037/0255.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081037-52b7af80378b4e6f9495871e6f7b2b52/0255.webp) |
| `reveal_random_items_quality_category__count_2` | 随机显示2件藏品的品质和品类。 | 4★ | 18（18局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,200, 公示×3)；富豪场(公示×1) | `confirmed` | [20261204-073626/0287.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073626-976230fbcff94057a9f3d5e590a11b50/0287.webp) |
| `reveal_random_items_quality_category__count_3` | 随机显示3件藏品的品质和品类。 | 4★ | 21（21局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,200, 公示×3) | `confirmed` | [20261204-085850/0208.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-085850-1d03156972784ad990782d5c5d6709ce/0208.webp) |
| `reveal_random_items_quality_category__count_4` | 随机显示4件藏品的品质和品类。 | 5★ | 11（11局） | 大众场(公示×1)；新贵场(买:3,000, 起拍:2,600, 公示×1)；富豪场(买:6,000) | `confirmed` | [20261204-081037/0019.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081037-52b7af80378b4e6f9495871e6f7b2b52/0019.webp) |
| `reveal_random_items_quality_category__count_5` | 随机显示5件藏品的品质和品类。 | 5★ | 15（15局） | 新贵场(买:3,000, 起拍:2,600)；富豪场(买:6,000, 起拍:5,000, 公示×1) | `confirmed` | [20261204-073143/0161.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073143-c460ca46ae2e4d32b8a2a948f147ad7a/0161.webp) |
| `reveal_random_items_quality_category__count_6` | 随机显示6件藏品的品质和品类。 | 6★ | 1（1局） | 新贵场(起拍:3,000) | `confirmed` | [20261204-081037/0215.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081037-52b7af80378b4e6f9495871e6f7b2b52/0215.webp) |

### 随机显示藏品的品质和轮廓

类型 ID: `reveal_random_items_quality_outline` · 范围: `random_items` · 揭示: `outline, quality` · 图标: `magnifier` · 总计 84 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_random_items_quality_outline__count_1` | 随机显示1件藏品的品质和轮廓。 | 3★ | 32（32局） | 大众场(买:1,000, 起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×3)；富豪场(买:6,000, 公示×1) | `confirmed` | [20261204-073626/0017.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073626-976230fbcff94057a9f3d5e590a11b50/0017.webp) |
| `reveal_random_items_quality_outline__count_2` | 随机显示2件藏品的品质和轮廓。 | 4★ | 22（22局） | 大众场(买:1,000, 起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×1)；富豪场(买:6,000, 起拍:4,000, 公示×1) | `confirmed` | [20261204-073626/0213.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073626-976230fbcff94057a9f3d5e590a11b50/0213.webp) |
| `reveal_random_items_quality_outline__count_3` | 随机显示3件藏品的品质和轮廓。 | 5★ | 10（10局） | 新贵场(买:3,000, 起拍:2,600, 公示×2)；富豪场(买:6,000) | `confirmed` | [20261204-082702/0081.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-082702-f66332274b924eb18fc261bf3ee3f7d5/0081.webp) |
| `reveal_random_items_quality_outline__count_4` | 随机显示4件藏品的品质和轮廓。 | 5★ | 14（14局） | 大众场(买:1,000, 公示×1)；新贵场(买:3,000, 起拍:2,600, 公示×1)；富豪场(起拍:5,000) | `confirmed` | [20261204-073143/0161.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073143-c460ca46ae2e4d32b8a2a948f147ad7a/0161.webp) |
| `reveal_random_items_quality_outline__count_5` | 随机显示5件藏品的品质和轮廓。 | 6★ | 2（2局） | 新贵场(买:3,000)；富豪场(买:6,000) | `confirmed` | [20261206-051941/0176.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-051941-809f99e27b924ecba2692f0e13ab680b/0176.webp) |
| `reveal_random_items_quality_outline__count_6` | 随机显示6件藏品的品质和轮廓。 | 6★ | 4（4局） | 新贵场(买:3,000, 起拍:3,000) | `confirmed` | [20261206-055934/0174.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-055934-c43536ed1c384d44aec9e4375fb896a0/0174.webp) |

### 显示指定品质藏品的轮廓

类型 ID: `reveal_rank_outline` · 范围: `rank` · 筛选: `rank` · 揭示: `outline` · 图标: `magnifier` · 总计 22 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `reveal_rank_outline__rank_A` | 显示所有A级藏品的轮廓。 | 4★ | 4（4局） | 大众场(起拍:800)；新贵场(起拍:2,200) | `confirmed` | [20261204-112901/0192.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-112901-26a01f86224d496d9afdc2902c7b0291/0192.webp) |
| `reveal_rank_outline__rank_B` | 显示所有B级藏品的轮廓。 | 3★ | 2（2局） | 新贵场(起拍:1,800) | `confirmed` | [20261204-110628/0240.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-110628-299f4ac235e640be8c921ce5c212cc1a/0240.webp) |
| `reveal_rank_outline__rank_C` | 显示所有C级藏品的轮廓。 | 2★ | 11（11局） | 大众场(买:1,000, 起拍:600)；新贵场(买:3,000, 起拍:1,400)；富豪场(起拍:2,000) | `confirmed` | [20261204-085404/0254.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-085404-875f7a6201b04c2cabca6361e190c872/0254.webp) |
| `reveal_rank_outline__rank_S` | 显示所有S级藏品的轮廓。 | 5★ | 3（3局） | 新贵场(买:3,000, 起拍:2,600) | `confirmed` | [20261206-052923/0131.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-052923-3f66f55a59964db88091adff6de490b2/0131.webp) |
| `reveal_rank_outline__rank_Z` | 显示所有Z级藏品的轮廓。 | 6★ | 2（2局） | 新贵场(买:3,000)；富豪场(起拍:6,000) | `confirmed` | [20261204-105141/0018.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-105141-2b1d700b7a7741bcb32a447f3223b358/0018.webp) |


## 二、数值与统计类线索

### 全仓藏品每格均价

类型 ID: `stat_all_avg_per_cell` · 范围: `all` · 指标: `avg_per_cell` (`coin/cell`) · 图标: `coin` · 总计 4 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_all_avg_per_cell__default` | 所有藏品占格每格的均价为？ | 6★ | 4（4局） | 新贵场(买:3,000)；富豪场(买:6,000) | `confirmed` | [20261206-061422/0053.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-061422-7eef55ec288d4906af07c150ccfd1798/0053.webp) |

### 全仓藏品总数量

类型 ID: `stat_all_count` · 范围: `all` · 指标: `count` (`item`) · 图标: `calculator` · 总计 5 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_all_count__default` | 所有藏品的总数量为？件。 | 5★ | 5（5局） | 大众场(起拍:900)；新贵场(买:3,000, 起拍:2,600) | `confirmed` | [20261204-081724/0035.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081724-9e1299e6a60f405b83dd24645d47eaec/0035.webp) |

### 全仓藏品最高品质

类型 ID: `stat_all_highest_quality` · 范围: `all` · 指标: `highest_quality` (`quality`) · 图标: `diamond` · 总计 39 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_all_highest_quality__default` | 本场藏品的最高品质为？ | 2★ | 39（39局） | 大众场(买:1,000, 起拍:600)；新贵场(买:3,000, 起拍:1,400, 公示×7)；富豪场(起拍:2,000) | `confirmed` | [20261204-112011/0074.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-112011-0864e24be2914943ab7a6bf1d5728202/0074.webp) |

### 指定品类藏品平均单件价值

类型 ID: `stat_category_avg_per_item` · 范围: `category` · 筛选: `category` · 指标: `avg_per_item` (`coin/item`) · 图标: `coin` · 总计 94 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_category_avg_per_item__cat_apparel` | 服饰日用类藏品的平均单件价值为？ | 4★ | 16（16局） | 新贵场(买:3,000, 起拍:2,200, 公示×4)；富豪场(买:6,000, 起拍:4,000) | `confirmed` | [20261204-085027/0019.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-085027-4ec4b1c4a59a40f99beaaf49a3d08929/0019.webp) |
| `stat_category_avg_per_item__cat_collectible` | 收藏纪念类藏品的平均单件价值为？ | 4★ | 16（16局） | 大众场(买:1,000, 起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×1)；富豪场(买:6,000, 起拍:4,000) | `confirmed` | [20261204-114308/0062.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-114308-c8c81552ff924ca380cbceee83de6c32/0062.webp) |
| `stat_category_avg_per_item__cat_industrial` | 工业物资藏品的平均单件价值为？ | 4★ | 13（13局） | 大众场(起拍:800)；新贵场(买:3,000, 起拍:2,200)；富豪场(起拍:4,000) | `confirmed` | [20261206-060458/0008.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-060458-d1f041c1f8f54c7695cfb2bd9518893b/0008.webp) |
| `stat_category_avg_per_item__cat_jewelry` | 珠宝饰品类藏品的平均单件价值为？ | 4★ | 20（20局） | 新贵场(买:3,000, 起拍:2,200, 公示×6)；富豪场(买:6,000) | `confirmed` | [20261204-081422/0165.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081422-9e98556ee3504ac7b3a4ee91a3fe7240/0165.webp) |
| `stat_category_avg_per_item__cat_media` | 音像文件类藏品的平均单件价值为？ | 4★ | 13（13局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,200) | `confirmed` | [20261206-050513/0041.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-050513-1bb501e1098f45bebcdb81158a2a5666/0041.webp) |
| `stat_category_avg_per_item__cat_tactical` | 战术装备类藏品的平均单件价值为？ | 4★ | 16（16局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,200, 公示×3)；富豪场(起拍:4,000) | `confirmed` | [20261206-053731/0008.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-053731-135ef70d403c4c9081b3f0294316f95c/0008.webp) |

### 指定品类藏品总价值

类型 ID: `stat_category_total_value` · 范围: `category` · 筛选: `category` · 指标: `total_value` (`coin`) · 图标: `coin` · 总计 30 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_category_total_value__cat_apparel` | 服饰日用类藏品的总价值为？ | 5★ | 5（5局） | 新贵场(买:3,000, 起拍:2,600)；富豪场(起拍:5,000, 公示×1) | `confirmed` | [20261204-090150/0218.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-090150-fb713d26116e4119b107916a692a98ff/0218.webp) |
| `stat_category_total_value__cat_collectible` | 收藏纪念类藏品的总价值为？ | 5★ | 2（2局） | 新贵场(公示×1)；富豪场(公示×1) | `confirmed` | [20261204-103824/0243.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-103824-1fb34420c8b04ec9bbb0491a10b39e5c/0243.webp) |
| `stat_category_total_value__cat_industrial` | 工业物资藏品的总价值为？ | 5★ | 2（2局） | 新贵场(买:3,000)；富豪场(买:6,000) | `confirmed` | [20261204-082702/0081.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-082702-f66332274b924eb18fc261bf3ee3f7d5/0081.webp) |
| `stat_category_total_value__cat_jewelry` | 珠宝饰品类藏品的总价值为？ | 5★ | 6（6局） | 大众场(公示×1)；新贵场(买:3,000, 起拍:2,600, 公示×1) | `confirmed` | [20261206-063111/0008.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-063111-340e2259b33b46b3a9d8f333e4f1cee4/0008.webp) |
| `stat_category_total_value__cat_media` | 音像文件类藏品的总价值为？ | 5★ | 9（9局） | 大众场(买:1,000, 起拍:900)；新贵场(起拍:2,600, 公示×2)；富豪场(起拍:5,000) | `confirmed` | [20261206-150719/0141.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-150719-fcd383f870cb4542860659fba6c9af8b/0141.webp) |
| `stat_category_total_value__cat_tactical` | 战术装备类藏品的总价值为？ | 5★ | 6（6局） | 新贵场(起拍:2,600, 公示×2)；富豪场(买:6,000) | `confirmed` | [20261206-155721/0010.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-155721-7eb9e70b18ab4286b1f62756c10295a9/0010.webp) |

### 随机最高品质藏品占格数

类型 ID: `stat_highest_quality_item_cells` · 范围: `extreme_item` · 筛选: `highest_quality` · 指标: `item_cells` (`cell`) · 图标: `grid` · 总计 35 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_highest_quality_item_cells__count_1` | 随机1件最高品质藏品的占格数为？格。 | 3★ | 35（35局） | 大众场(买:1,000, 起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×6)；富豪场(买:6,000, 起拍:3,000) | `confirmed` | [20261204-115211/0242.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-115211-2ac1edb8809c427b8ca5b294ab826580/0242.webp) |

### 随机最高品质藏品价值

类型 ID: `stat_highest_quality_item_value` · 范围: `extreme_item` · 筛选: `highest_quality` · 指标: `item_value` (`coin`) · 图标: `coin` · 总计 4 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_highest_quality_item_value__count_1` | 随机1件最高品质藏品的价值为？ | 5★ | 4（4局） | 新贵场(买:3,000, 起拍:2,600, 公示×1) | `confirmed` | [20261204-104730/0111.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-104730-25e91d20405d47839c18e69f4b0f00c2/0111.webp) |

### 指定占格数藏品平均单件价值

类型 ID: `stat_item_size_avg_per_item` · 范围: `item_size` · 筛选: `item_size` · 指标: `avg_per_item` (`coin/item`) · 图标: `coin` · 总计 84 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_item_size_avg_per_item__cells_1` | 所有占格恰好为1格的藏品，其平均单件价值为？ | 4★ | 24（24局） | 大众场(买:1,000, 起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×3)；富豪场(买:6,000, 起拍:4,000)；未知(买:3,000) | `confirmed` | [20261206-051648/0012.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-051648-4fb7553bda484d6d97b634ed9972db74/0012.webp) |
| `stat_item_size_avg_per_item__cells_2` | 所有占格恰好为2格的藏品，其平均单件价值为？ | 4★ | 23（23局） | 大众场(买:1,000, 起拍:800, 公示×1)；新贵场(买:3,000, 起拍:2,200)；富豪场(买:6,000, 起拍:4,000, 公示×2) | `confirmed` | [20261204-081037/0159.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081037-52b7af80378b4e6f9495871e6f7b2b52/0159.webp) |
| `stat_item_size_avg_per_item__cells_4` | 所有占格恰好为4格的藏品，其平均单件价值为？ | 4★ | 19（19局） | 大众场(起拍:800, 公示×1)；新贵场(买:3,000, 起拍:2,200, 公示×2)；富豪场(起拍:4,000) | `confirmed` | [20261204-104313/0129.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-104313-7b90887fe5ae4381bf3576b511a76a83/0129.webp) |
| `stat_item_size_avg_per_item__cells_6` | 所有占格恰好为6格的藏品，其平均单件价值为？ | 4★ | 18（18局） | 大众场(买:1,000, 起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×4) | `confirmed` | [20261204-113452/0056.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-113452-ecdd331132534b92b6563c0f44ddee01/0056.webp) |

### 随机占格最多藏品价值

类型 ID: `stat_max_cells_item_value` · 范围: `extreme_item` · 筛选: `max_cells` · 指标: `item_value` (`coin`) · 图标: `coin` · 总计 26 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_max_cells_item_value__count_1` | 随机1件占格最多藏品的价值为？ | 3★ | 26（26局） | 大众场(买:1,000, 起拍:700, 公示×1)；新贵场(买:3,000, 起拍:1,800, 公示×1)；富豪场(买:6,000, 起拍:3,000) | `confirmed` | [20261206-162152/0008.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-162152-f9b38cde6aaa4452ab3e653133a2fe41/0008.webp) |

### 指定品质藏品平均单件价值

类型 ID: `stat_rank_avg_per_item` · 范围: `rank` · 筛选: `rank` · 指标: `avg_per_item` (`coin/item`) · 图标: `coin` · 总计 13 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_rank_avg_per_item__rank_A` | 所有A级藏品的平均单件价值为？ | 4★ | 6（6局） | 新贵场(买:3,000, 起拍:2,200, 公示×1) | `confirmed` | [20261206-061422/0095.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-061422-7eef55ec288d4906af07c150ccfd1798/0095.webp) |
| `stat_rank_avg_per_item__rank_S` | 所有S级藏品的平均单件价值为？ | 5★ | 6（6局） | 新贵场(买:3,000, 起拍:2,600, 公示×3) | `confirmed` | [20261206-050513/0041.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-050513-1bb501e1098f45bebcdb81158a2a5666/0041.webp) |
| `stat_rank_avg_per_item__rank_Z` | 所有Z级藏品的平均单件价值为？ | 6★ | 1（1局） | 富豪场(起拍:6,000) | `confirmed` | [20261206-154910/0116.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-154910-74fd51a925aa4d44a68cc17f0dc12b08/0116.webp) |

### 指定品质藏品总数量

类型 ID: `stat_rank_count` · 范围: `rank` · 筛选: `rank` · 指标: `count` (`item`) · 图标: `calculator` · 总计 160 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_rank_count__rank_A` | 所有A级藏品的总数量为？件。 | 4★ | 21（21局） | 大众场(起拍:800)；新贵场(买:3,000, 起拍:2,200, 公示×4)；富豪场(买:6,000, 起拍:4,000) | `confirmed` | [20261204-081037/0159.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081037-52b7af80378b4e6f9495871e6f7b2b52/0159.webp) |
| `stat_rank_count__rank_B` | 所有B级藏品的总数量为？件。 | 3★ | 65（65局） | 大众场(买:1,000, 起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×9)；富豪场(买:6,000, 起拍:3,000) | `confirmed` | [20261204-080549/0039.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-080549-d940daa395f947a0a065caf68ec8ae1a/0039.webp) |
| `stat_rank_count__rank_C` | 所有C级藏品的总数量为？件。 | 2★ | 59（59局） | 大众场(买:1,000, 起拍:600)；新贵场(买:3,000, 起拍:1,400, 公示×2)；富豪场(买:6,000) | `confirmed` | [20261204-081422/0018.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081422-9e98556ee3504ac7b3a4ee91a3fe7240/0018.webp) |
| `stat_rank_count__rank_S` | 所有S级藏品的总数量为？件。 | 5★ | 14（14局） | 新贵场(买:3,000, 起拍:2,600, 公示×5)；富豪场(公示×1) | `confirmed` | [20261206-064939/0074.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261206-064939-71f285dbd70f47e0bca92bf10f7b4a94/0074.webp) |
| `stat_rank_count__rank_Z` | 所有Z级藏品的总数量为？件。 | 6★ | 1（1局） | 新贵场(买:3,000) | `confirmed` | [20261204-081422/0165.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-081422-9e98556ee3504ac7b3a4ee91a3fe7240/0165.webp) |

### 指定品质藏品总占格数

类型 ID: `stat_rank_total_cells` · 范围: `rank` · 筛选: `rank` · 指标: `total_cells` (`cell`) · 图标: `grid` · 总计 111 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_rank_total_cells__rank_A` | 所有A级藏品的总占格数为？格。 | 4★ | 31（31局） | 大众场(买:1,000, 公示×1)；新贵场(买:3,000, 起拍:2,200, 公示×3)；富豪场(买:6,000) | `confirmed` | [20261204-072838/0096.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-072838-844215e18e324f63b6fceb36d332c018/0096.webp) |
| `stat_rank_total_cells__rank_B` | 所有B级藏品的总占格数为？格。 | 3★ | 58（58局） | 大众场(买:1,000, 起拍:700, 公示×1)；新贵场(买:3,000, 起拍:1,800, 公示×6)；富豪场(买:6,000, 起拍:3,000) | `confirmed` | [20261204-080201/0032.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-080201-708309030cb14b0d9dce5b8c53c107e6/0032.webp) |
| `stat_rank_total_cells__rank_S` | 所有S级藏品的总占格数为？格。 | 5★ | 22（22局） | 大众场(买:1,000)；新贵场(买:3,000, 起拍:2,600, 公示×3)；富豪场(买:6,000, 起拍:5,000) | `confirmed` | [20261204-084032/0029.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-084032-e36a40dff21942099acd8d9f911ec83b/0029.webp) |

### 指定品质藏品总价值

类型 ID: `stat_rank_total_value` · 范围: `rank` · 筛选: `rank` · 指标: `total_value` (`coin`) · 图标: `coin` · 总计 38 次

| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |
| --- | --- | :---: | ---: | --- | :---: | --- |
| `stat_rank_total_value__rank_B` | 所有B级藏品的总价值为？ | 3★ | 20（20局） | 大众场(起拍:700)；新贵场(买:3,000, 起拍:1,800, 公示×5)；富豪场(买:6,000) | `confirmed` | [20261204-073143/0082.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-073143-c460ca46ae2e4d32b8a2a948f147ad7a/0082.webp) |
| `stat_rank_total_value__rank_C` | 所有C级藏品的总价值为？ | 2★ | 18（18局） | 大众场(买:1,000, 起拍:600, 公示×2)；新贵场(买:3,000, 起拍:1,400, 公示×2) | `confirmed` | [20261204-085027/0221.webp](file:///F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches/20261204-085027-4ec4b1c4a59a40f99beaaf49a3d08929/0221.webp) |
