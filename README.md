# Apple App Store 查证

**这个 skill 帮开发者在动手写代码之前，用苹果官方数据查清一个品类里谁在收费、用户在骂什么、哪个关键词还有空位，并到真实商店复核后给出这个品类能不能打的判断。**

用苹果官方的两个公开接口，查证 App Store 上任何一个 App 还活不活、用户在骂什么、一个关键词被谁占着。免登录，不要密钥，全部数据来自苹果官方，适合选品调研和竞品案头补证。

## 能查什么

- **体征**：评分、评分总数、价格、当前版本发布日期、首发日期、商店描述。版本停在几年前加评分停涨，就是一个正在死去但还在收费的产品。
- **差评主题**：拉最近 150 到 500 条评论，数 1 到 3 星占比，再按同步丢数据、闪退、逼订阅、登录、客服失联、导出备份、广告七类数骂声集中在哪，这就是切入的伤口。
- **评论断流**：最新一条评论的日期。评论停在一年以上，说明用户已经流散，窗口在关。
- **关键词占位**：输入一个词，返回前 20 到 50 名的评分量和价格形态，判断这个词是被大厂占死还是有空位。
- **评分增速**：评分总数是累计值，隔一周各存一次快照，差值就是这段时间新增的评分量，是这个产品还在卖的硬证据，装不出来。

## 用法

```bash
# 按关键词查占位（词、国家代码、返回条数）
python3 scripts/apple_check.py search "checkbook register" US 20

# 查单个或多个 App 的体征
python3 scripts/apple_check.py vitals 469331073 US

# 拉评论 digest（App ID、国家代码、页数，每页 50 条）
python3 scripts/apple_check.py reviews 659063449 US 3

# 存评分快照（追加到 scripts 旁的 snapshots.csv，隔周再跑算增速）
python3 scripts/apple_check.py snapshot 469331073,659063449 US

# 打印真实商店复核用的地址（App 页可直接读，搜索页要用真实浏览器打开读顺序）
python3 scripts/apple_check.py store US 469331073
python3 scripts/apple_check.py searchurl US "checkbook register"
```

## 最后一步：上真实商店复核

接口给的数字和真实 App Store 里看到的会有出入，这个 skill 的最后一步是打开真实商店页逐项核对，给出最终裁决：

- 在 App 页上核对评分总数、平均分、价格、当前版本和发布日期（商店页平均分四舍五入到一位小数，只差取整算一致）。
- 在商店搜索页上按出现顺序核对关键词前 10 名，接口的相关性顺序只作格局参考，名次以现查为准。
- 差异逐项列出并判断来源（接口缓存延迟、取整、分区、排序机制），评分总数冲突时以商店页现读为准。

国家代码用商店区域，如 US、CN、JP。脚本按官方每分钟约 20 次的限速自动节流。

## 数据源

- iTunes Search API：`https://itunes.apple.com/search` 与 `https://itunes.apple.com/lookup`
- 评论 RSS：`https://itunes.apple.com/<cc>/rss/customerreviews/page=<n>/id=<id>/sortby=mostrecent/json`，把 mostrecent 换成 mosthelpful 按最有帮助排序

## 边界

- 这两个接口没有收入数据，收入量级要用第三方估算并标明是估算，不要把评分总数换算成收入。
- 搜索接口返回的是相关性排序，和手机商店里的真实搜索名次接近但不完全一致，判格局够用，判精确名次要去商店里实看。
- 评论只覆盖苹果生态，每个国家区单独拉，安卓侧没有等价的公开接口。

## 作为 Skill 使用

本仓库遵循通用的 Agent Skills 格式：`SKILL.md` 开头带 name 和 description 的标准头，正文是与平台无关的方法说明，脚本在 `scripts/` 下，只依赖 Python 3。支持这个格式的智能体（如 Claude Code、Codex、Cursor、GitHub Copilot 等）把整个文件夹放进各自的 skills 目录即可识别和调用。最后一步上真实商店复核需要浏览器能力，没有浏览器能力的智能体可以只跑脚本部分，把复核地址交给人手动打开。
