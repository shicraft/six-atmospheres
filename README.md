# 静谧六境 · Six Atmospheres

一套为 **Google Antigravity** 桌面端打造的 **6 大意境 · 8 套深浅动态主题（5 深色 + 3 浅色）** 插件包，包含 **~11 秒无缝循环电影级物理动态首页与聊天框壁纸**、**60fps 轻量矢量阅读栏氛围层（自动响应减弱动态效果）**，以及**内置左侧边栏「静谧六境」交互式透明度工作台**。

## 包含主题（5 深色 + 3 浅色）

| 序号 | 主题名称 | 模式 | 风格与动态意境 | 默认聊天透明度 |
| :---: | :--- | :---: | :--- | :---: |
| 1 | **黑沙滩 · Black Sand** | 深色 Dark | 冰岛玄武岩海柱遮挡卷动海雾、湿黑沙微潮汐浪涌、高空翱翔海鸟与风斜飘雪 | `0.48` |
| 2 | **雨夜霓虹 · Rainy Neon** | 深色 Dark | 玻璃水滴球面折射暖琥珀/青蓝霓虹散景、慢速粘滑湿痕与窗外细雨 | `0.62` |
| 3 | **暗夜沙丘 · Dark Dune** | 深色 Dark | 暮色微云缓缓流过天际，沿 S 形沙脊与左峰风切剥离的古铜风沙细丝 | `0.62` |
| 4 | **水墨山峦 · Ink Mountains** | 浅色 Light | 宋画温润熟宣意境，远山间三层流云、人字形舒展白鹤与飘落浅墨竹叶 | `0.58` |
| 5 | **青苔竹林 · Mossy Bamboo** | 深色 Dark | 京都雨后林间流雾、弹性轻摇竹梢、苔石斑驳木漏れ日、飘落竹叶与暖黄流萤 | `0.60` |
| 5L | **青苔竹林 · Mossy Bamboo** | 浅色 Light | 京都晨雾青釉竹庭院，轻摇竹梢、晨曦斜射木漏れ日与雾中半透竹叶 | `0.56` |
| 6 | **清水混凝土 · Concrete Light** | 深色 Dark | 安藤忠雄风板模混凝土墙，30° 午后天光内摇曳窗外树影与暖金浮尘 | `0.44` |
| 6L | **清水混凝土 · Concrete Light** | 浅色 Light | 阳光美术馆浅色清水混凝土墙，物理柔影摇曳树梢与通透微尘光晕 | `0.54` |

> 同名配对主题（如 `青苔竹林` 与 `清水混凝土` 的深色/浅色版）会在 Antigravity 外观设置中随深浅模式自动分组显示。

## 安装方式

### macOS / Linux

```bash
git clone https://github.com/shicraft/six-atmospheres.git ~/.gemini/config/plugins/six-atmospheres
```

### Windows (PowerShell)

```powershell
git clone https://github.com/shicraft/six-atmospheres.git "$env:USERPROFILE\.gemini\config\plugins\six-atmospheres"
```

### 启用与切换主题

1. 如果 Antigravity 正在运行，重启一次客户端（或刷新插件页）让客户端识别新目录与左侧边栏入口。
2. 打开 **Settings > Appearance > Preset**（或在 **Plugins / Customizations** 中找到 **静谧六境 (Six Atmospheres)**），选择任意主题点击 **Apply** 即可生效。
3. 打开 **New chat（首页）** 与 **任意对话页** 即可分别预览首页与聊天框双动态背景。

## 自由调节壁纸透明度（3 种方式）

插件提供**左侧边栏交互面板**、**对话自然语言技能 `/six-atmospheres-opacity`** 以及**零依赖 Python 脚本 `scripts/set-opacity.py`**，支持首页（`home`）、聊天框（`chat`）与阅读栏氛围层（`chatColumn`）透明度独立调节（范围 `0.05 – 1.0`）：

### 方式一：点击左侧边栏「静谧六境」交互工作台（推荐）

安装启用后，Antigravity 左侧边栏（以及右侧边栏 `+` 菜单）会自动出现 **「静谧六境」** 入口：
- **本页一键换肤**：首次在插件页或 **Settings > Appearance > Preset** 选用一次置顶的 **`✦ 静谧六境 · 随工作台切换`** 后，之后只需在「静谧六境」工作台点击任意主题卡片上的 **「设为当前主题」**，即可实时切换深色/浅色主题（深色与浅色槽位独立记忆，配合系统自动深浅切换时可分别指定白天与夜晚主题）；
- **实景预览与滑块调透**：支持按 `全部 / 深色 / 浅色` 筛选，切换 `聊天框 / 首页` 模拟预览，实时拖动 3 路透明度滑块自动同步到工作台联动主题；
- **一键全局档位**：内置 4 档预设 **低调 (`subtle`) / 均衡 (`balanced`) / 通透 (`vivid`) / 全亮 (`full`)**。

### 方式二：直接在 Antigravity 对话中调节

直接对 Agent 说（或输入 `/six-atmospheres-opacity`）：
- `打开静谧六境交互面板`
- `把静谧六境所有主题的聊天背景透明度调到 0.75`
- `把静谧六境浅色主题切换到通透档（vivid）`
- `只把水墨山峦和青苔竹林的聊天壁纸调亮 15%`

### 方式三：命令行一键调节

```bash
# 查看当前全部 8 套主题透明度
python3 ~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py --show

# 一键切换档位：subtle / balanced / vivid / full
python3 ~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py --preset vivid

# 只调整浅色或深色主题
python3 ~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py --theme 浅色 --chat 0.65

# 只微调单套或多套主题（支持序号 01-06/05l/06l、中文、英文关键字，支持 +/- 相对增减）
python3 ~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py --theme 水墨,竹林浅 --chat +0.15
```

> **提示**：如果你在 Antigravity 外观设置中开启了 **Strong contrast**，客户端会自动在聊天壁纸上额外叠一层 55% 的遮罩；此时建议使用「通透」或「全亮」档。修改完成后，若当前已应用的主题未立即刷新，在主题列表重新点击一次 **Apply**（或切一下再切回）即可立刻生效。

## 一键导入自定义背景图（新增 `/six-atmospheres-add-theme` 技能）

以后找到喜欢的静态壁纸（山水、风景、建筑、暗调或浅调），直接把图片发给 Agent 或给出路径，运行 `/six-atmospheres-add-theme`（或说「用这张图加一个静谧六境主题」），即可按「水墨山峦」同款物理动态引擎一键完成：
- 生成约 11 秒 `21.7fps` 无缝循环动态 WebP（`< 4 MiB`、零全局闪烁，支持流云/雾气、根部锚定树影摇曳、人字形飞鹤与弧形飘叶按画面按需开关）；
- 自动提取并校验 WCAG AA/AAA 深/浅配色方案、60fps 阅读栏 SVG 与工作台封面缩略图；
- 自动输出 Antigravity 首页遮罩模拟帧供快速复检，完成后直接出现在左侧边栏 **「静谧六境」** 工作台内。

## 同步更新

```bash
cd ~/.gemini/config/plugins/six-atmospheres && git pull
```
