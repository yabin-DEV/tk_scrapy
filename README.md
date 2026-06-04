# tk-scrapy

一个轻量的 TikTok 博主主页信息批量采集工具。读取账号列表，输出粉丝量、简介、标签、地区判断、博主类型、置信度、联系方式和评分。

## 核心说明

- **粉丝量**：解析 TikTok 公开主页 JSON（`__universal_data_for_rehydration__`），读取完整数字。
- **地区**：页面有明确地区字段时高置信度；否则根据输入 hint、简介语言、国家关键词推断，输出置信度和来源。
- **博主类型**：多语言关键词规则分类（home / crafts / art / lifestyle / business）。输入表可填 `type_hint` 强制覆盖。
- **反爬策略**：内置限速、随机间隔、重试、断点续跑、区域浏览器上下文。不会绕过验证码、登录墙或平台安全校验。
- **发现模式**：Playwright 浏览器访问 TikTok 标签页，滚动触发懒加载，拦截内部 API 获取视频作者列表。

## 前置准备

### 1. 环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -r requirements.txt
python -m playwright install chromium
```

### 2. VPN

discover 模式需要出口 IP 能正常访问 TikTok。

- **运行前确认**：在浏览器打开 `https://www.tiktok.com/tag/homedecor` 能正常加载。
- **如大量标签页返回空数据**：切换 VPN 节点（推荐住宅 IP）。
- 每个国家对应一个 VPN 区域，发现时通过 `proxy_region` 配置使用对应 locale/timezone 上下文。

### 3. 配置文件

项目已包含多个配置文件：

| 文件 | 用途 |
|---|---|
| `config.example.yaml` | 默认配置（通用 run 模式） |
| `prospect_fast.yaml` | 高速发现配置（concurrency=5, delay 0.5-1.5s） |
| `prospect.amazon_home_craft.yaml` | 原始 Amazon 发现配置 |

关键配置项说明：

```yaml
crawler:
  concurrency: 5              # 并发数（1-5，越高越快但不稳定）
  min_delay_seconds: 0.5      # 请求间最小延迟（秒）
  max_delay_seconds: 1.5      # 请求间最大延迟（秒）
  retries: 2                  # 失败重试次数
  navigation_timeout_ms: 30000 # 页面加载超时
  headless: true              # 是否无头模式
  save_raw: false             # 是否保存原始 HTML

regions:
  us:
    locale: en-US
    timezone_id: America/New_York
  de:
    locale: de-DE
    timezone_id: Europe/Berlin
  fr:
    locale: fr-FR
    timezone_id: Europe/Paris
  es:
    locale: es-ES
    timezone_id: Europe/Madrid
  gb:
    locale: en-GB
    timezone_id: Europe/London
  it:
    locale: it-IT
    timezone_id: Europe/Rome

classification:
  min_category_confidence: 0.35  # 分类置信度阈值
```

> 如需代理，在 `regions.*.proxy` 填入代理地址。

## 使用方法

### 模式一：批量采集（run）

读取已知账号列表，采集每个账号的主页信息。

```powershell
# 使用安装命令
tk-scrapy run --input creators.csv --output output/profiles.xlsx --config config.yaml

# 不安装直接运行
python -m tk_scrapy run --input creators.csv --output output/profiles.xlsx --config config.yaml
```

输入文件支持 CSV / TXT / XLSX：

```csv
username,region_hint,type_hint,proxy_region
creator1,US,,us
creator2,DE,home,de
creator3,FR,crafts,fr
```

**断点续跑**：

```powershell
# 默认断点续跑（跳过已成功的账号）
tk-scrapy run --input creators.csv --output output/profiles.xlsx --config config.yaml

# 不续跑，重新全部采集
tk-scrapy run --input creators.csv --output output/profiles.xlsx --no-resume
```

### 模式二：博主发现（discover）

搜索 TikTok 标签页，发现目标市场的博主候选并采集。

#### 单次发现一个市场

```powershell
# 美国市场 200 个博主
python -m tk_scrapy discover --output output/us_leads.xlsx --config prospect_fast.yaml --markets US=200 --max-search-pages 100 --stop-after-empty-searches 80 --deep-contact

# 德国市场 200 个博主
python -m tk_scrapy discover --output output/germany_leads.xlsx --config prospect_fast.yaml --markets DE=200 --max-search-pages 50 --stop-after-empty-searches 80 --deep-contact

# 西班牙市场 200 个博主
python -m tk_scrapy discover --output output/spain_leads.xlsx --config prospect_fast.yaml --markets ES=200 --max-search-pages 100 --stop-after-empty-searches 80 --deep-contact

# 英国市场 200 个博主
python -m tk_scrapy discover --output output/uk_leads.xlsx --config prospect_fast.yaml --markets GB=200 --max-search-pages 100 --stop-after-empty-searches 80 --deep-contact

# 法国市场 200 个博主
python -m tk_scrapy discover --output output/france_leads.xlsx --config prospect_fast.yaml --markets FR=200 --max-search-pages 30 --deep-contact
```

#### 同时发现多个市场

```powershell
python -m tk_scrapy discover --output output/all_markets.xlsx --config prospect_fast.yaml --markets US=200,GB=200,DE=200,FR=200,ES=200 --max-search-pages 100 --stop-after-empty-searches 80 --deep-contact
```

#### 参数说明

| 参数 | 说明 | 推荐值 |
|---|---|---|
| `--output` | 输出文件路径 | `output/xxx_leads.xlsx` |
| `--config` | YAML 配置文件 | `prospect_fast.yaml`（高速） |
| `--markets` | 目标市场配额 | `US=200`、`DE=200` 等 |
| `--keyword` | 自定义搜索关键词（可重复） | `--keyword "home decor"` |
| `--max-search-pages` | 最大标签页扫描数 | 50-100 |
| `--stop-after-empty-searches` | 连续空标签页阈值（超过则停止发现） | 60-80 |
| `--deep-contact` | 深入访问博主网站获取邮箱 | 建议开启 |

#### 累积追加（多次运行不覆盖）

重复运行同一输出文件会自动累积去重，不会覆盖已有数据：

```powershell
# 第 1 轮：发现 50 个
python -m tk_scrapy discover --output output/germany_leads.xlsx --config prospect_fast.yaml --markets DE=200 --max-search-pages 50 --deep-contact

# 第 2 轮：累积到 80 个
python -m tk_scrapy discover --output output/germany_leads.xlsx --config prospect_fast.yaml --markets DE=200 --max-search-pages 50 --deep-contact

# 第 N 轮：直到达到 200
```

### 扩展搜索标签

搜索标签定义在 `src/tk_scrapy/prospecting.py` 的 `MARKET_HASHTAGS` 字典中：

```python
MARKET_HASHTAGS = {
    "US": ["homedecor", "homeorganization", ...],
    "DE": ["einrichten", "diyde", "basteln", ...],
    "FR": ["decomaison", "bricolage", "faitmain", ...],
    "ES": ["decoracionhogar", "manualidades", ...],
    "GB": ["homedecoruk", "diyuk", "craftsuk", ...],
    "IT": ["arredamento", "decorazione", ...],
}
```

编辑此字典可自定义每个市场的搜索标签。修改后重新运行即可。

## 输出字段

| 字段 | 说明 |
|---|---|
| `username` | TikTok 用户名 |
| `display_name` | 显示名称 |
| `follower_count` | 粉丝数 |
| `following_count` | 关注数 |
| `likes_count` | 获赞数 |
| `video_count` | 视频数 |
| `bio` | 自我介绍 |
| `tags` | 页面标签 |
| `region_code` | 推断地区代码（如 DE、US） |
| `region_name` | 地区名称 |
| `region_confidence` | 地区置信度（0.38-0.95） |
| `region_source` | 地区推断来源 |
| `category` | 博主分类（home/crafts/art/lifestyle/business） |
| `category_confidence` | 分类置信度 |
| `emails` | 公开的邮箱 |
| `websites` | 公开的网站链接 |
| `instagram` | Instagram 账号 |
| `youtube` | YouTube 频道 |
| `lead_score` | 线索评分（0-1，越高越好） |
| `lead_reason` | 评分依据 |
| `target_market` | 目标市场 |
| `status` | 采集状态（ok / error） |
| `error` | 错误信息 |

## Lead Scoring 评分

评分公式：

- **分类权重 45%**：分类在 home / crafts / art / lifestyle / business 范围内则得分
- **地区权重 35%**：region_confidence 越高得分越高
- **联系方式权重 20%**：有邮箱 12%，有网站 8%
- **状态权重 10%**：status="ok" 得 10%

筛选规则：
- 必须 status="ok"
- region_confidence >= 0.6
- category 在允许列表中且 confidence >= 0.35

## 常见问题

**Q: 发现模式大量标签页返回 0？**
A: VPN 出口 IP 对 TikTok 访问受限。切换 VPN 节点（推荐住宅 IP）。

**Q: GBK 编码错误？**
A: 使用 `python -X utf8` 运行：
```powershell
python -X utf8 -m tk_scrapy discover ...
```

**Q: 权限错误（PermissionError）？**
A: 关闭打开的 Excel 文件后重新运行。

**Q: 如何提高发现速度？**
A: 使用 `prospect_fast.yaml`（concurrency=5, delay 0.5-1.5s），关闭 `save_raw`。

**Q: 如何确保地区准确？**
A: 使用对应国家 VPN + 对应 `proxy_region` 配置。run 模式可填 `region_hint`。

## 项目结构

```
tk_scrapy/
  src/tk_scrapy/
    cli.py              # CLI 入口
    config.py           # YAML 配置加载
    prospecting.py      # 发现模式（标签页搜索 + 评分）
    runner.py           # 批量采集循环
    public_client.py    # Playwright 浏览器采集器
    extractors.py       # JSON 解析器
    region.py           # 地区推断
    classifier.py       # 博主分类
    contacts.py         # 联系方式提取
    storage.py          # SQLite checkpoint + 输出写入
    models.py           # 数据模型
    inputs.py           # 输入解析
  config.example.yaml   # 默认配置
  prospect_fast.yaml    # 高速发现配置
  requirements.txt      # 冻结的依赖版本
  pyproject.toml        # 项目配置
```
