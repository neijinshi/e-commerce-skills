# 合规风险检查 · SOP

## 1. 目的

在上架/更新 Listing 前，用规则库把明显的违规风险筛出来，给出修改建议，降低下架/绩效通知/侵权投诉风险。

## 2. 输入字段

| 字段 | 说明 |
|---|---|
| asin / sku | 产品标识 |
| title | 标题 |
| bullet_1 … bullet_5（或 bullets，分号分隔） | 五点描述 |
| description | 产品描述 |
| search_terms | 后台搜索词 |
| main_image_text / image_notes | 主图/图片上的文字或描述（可选） |
| aplus_content | A+ 文案（可选） |
| brand | 品牌（可选，用于检测他人品牌词） |

## 3. 规则库

| 规则 | 匹配（不区分大小写） | 严重度 |
|---|---|---|
| 绝对化/排名 | best seller, bestseller, best-in-class, best in class, #1, no.1, no. 1, top rated, top seller, world's best, cheapest, guaranteed, 100%, 最, 第一, 全网最低, 绝对 | 高 |
| 医疗/功效 | cure, treat, heal, prevent disease, fda approved, medical grade, antibacterial, antimicrobial, antifungal, disinfect, kills 99, pain relief, 治疗, 杀菌, 抗菌, 医用 | 高 |
| 侵权/品牌词 | velcro, teflon, lycra, keurig, iphone, ipad, airpods, disney, lego, nike, adidas, yeti, stanley, tupperware, as seen on tv | 高 |
| 联系方式/引流 | 邮箱、电话号码、网址（http/www/.com）、二维码/qr code、whatsapp、contact us、visit our website、follow us | 高 |
| 促销/价格 | free shipping, discount, sale, % off, coupon, buy 1 get 1, limited time, best price, 包邮, 折扣, 促销, 秒杀 | 高（标题）/中 |
| 农药/EPA | pesticide, insecticide, repellent, flea, bed bug, mold killer, 杀虫, 驱蚊 | 高 |
| 环保/有机 | eco-friendly, eco friendly, biodegradable, 100% organic, non-toxic, 环保, 有机 | 中（未写认证时） |
| 主图违规 | 图片描述含 文字/text/水印/logo/边框/拼图/拼图 | 中 |
| 标题格式 | 字符数 >200（高）/ >180（中）；全大写单词占比 >60%；emoji 或 ! ? $ * ~ ^ 符号；同一单词重复 >3 次 | 中 |
| ST 格式 | 含逗号；字节数 >250；含品牌词；单词重复 | 低/中 |
| 字段缺失 | 五点 <5 条；描述为空；标题 <30 字符 | 低 |

## 4. 风险分级

```
高风险 = 任一“高”严重度问题
中风险 = 无“高” 且 “中” ≥ 2
低风险 = 仅有“低”
通过   = 无问题
```

## 5. 替换建议（示例）

best → trusted / quality；best seller → 删除；#1 → 删除；100% → high quality；cure → help care for；treat → care for；FDA approved → 删除（除非有真实批文）；free shipping → 删除（物流信息后台设置）；antibacterial → 删除（无 EPA 注册时）；eco-friendly → 需有认证再写。

## 6. 常见坑

- 规则命中 ≠ 一定违规（如 “best” 在品牌名中）→ 需人工复核。
- 商标/专利侵权需专业检索，本技能只做关键词初筛。
- 图片文字、A+、后端 ST 都要查。
- 不同类目（食品/化妆品/医疗器械/玩具/农药）有额外法规。
