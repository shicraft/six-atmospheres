# 静谧六境 · Six Atmospheres

一套为 **Google Antigravity** 桌面端打造的 6 套极简深色动态主题插件包，包含 **10.8 秒无缝循环物理动态首页与聊天框壁纸**、**60fps 轻量矢量阅读栏氛围层（自动响应减弱动态效果）**，以及**内置壁纸透明度自由调节功能**。

## 包含主题

| 序号 | 主题名称 | 风格与动态特点 | 默认聊天透明度 |
| :---: | :--- | :--- | :---: |
| 1 | **黑沙滩 · Black Sand** | 冰岛玄武岩海柱遮挡卷动海雾、湿黑沙微潮汐反光、冷灰蓝飘雪 | `0.48` |
| 2 | **雨夜霓虹 · Rainy Neon** | 玻璃水滴球面折射城市霓虹、慢速粘滑水痕、静谧琥珀/青蓝散景 | `0.62` |
| 3 | **暗夜沙丘 · Dark Dune** | 沿 S 形沙脊风切剥离的古铜风沙细丝与飞砂，深焙暖光暮色 | `0.62` |
| 4 | **水墨山峦 · Ink Mountains** | 宋画意境墨黑山巅前景，三层宣纸云海在山谷间缓缓流淌 | `0.56` |
| 5 | **青苔竹林 · Mossy Bamboo** | 京都雨后林间流雾、斑驳竹影日光（木漏れ日）与慢飘暖黄绿流萤 | `0.60` |
| 6 | **清水混凝土 · Concrete Light** | 安藤忠雄风板模混凝土墙，30° 斜射天光与光柱内缓缓升腾的暖白浮尘 | `0.44` |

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

1. 如果 Antigravity 正在运行，重启一次客户端（或刷新插件页）让客户端识别新目录。
2. 打开 **Settings > Appearance > Preset**（或在 **Plugins / Customizations** 中找到 **静谧六境 (Six Atmospheres)**），选择任意主题点击 **Apply** 即可生效。
3. 打开 **New chat（首页）** 与 **任意对话页** 即可分别预览首页与聊天框双动态背景。

## 自由调节壁纸透明度

插件已内置原生技能 `/six-atmospheres-opacity` 和零依赖脚本 `scripts/set-opacity.py`，支持**首页（`home`）、聊天框（`chat`）和阅读栏氛围层（`chatColumn`）**透明度独立调节（范围 `0.05 – 1.0`）：

### 方式一：直接在 Antigravity 对话中调节（推荐）

直接对 Agent 说（或输入 `/six-atmospheres-opacity`）：
- `把静谧六境所有主题的聊天背景透明度调到 0.75`
- `把静谧六境切换到通透档（vivid）`（内置 4 档：`subtle` 低调 / `balanced` 均衡 / `vivid` 通透 / `full` 全亮）
- `只把水墨山峦和黑沙滩的聊天壁纸调亮 15%`
- `查看静谧六境当前透明度`

### 方式二：命令行一键调节

```bash
# 查看当前全部主题透明度
python3 ~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py --show

# 一键切换档位：subtle / balanced / vivid / full
python3 ~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py --preset vivid

# 精确设定所有主题聊天框透明度（支持小数或百分比）
python3 ~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py --chat 0.75

# 只微调单套或多套主题（支持序号、中文、英文关键字，支持 +/- 相对增减）
python3 ~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py --theme 水墨,青苔 --chat +0.15
```

> **提示**：如果你在 Antigravity 外观设置中开启了 **Strong contrast**，客户端会自动在聊天壁纸上额外叠一层 55% 的暗色遮罩；此时建议使用 `--preset vivid` 或将 `--chat` 调到 `0.80–1.0`。修改完成后，如果当前已应用的主题没有立即刷新，在主题列表重新点击一次 **Apply**（或切一下再切回）即可立刻生效。

## 同步更新

```bash
cd ~/.gemini/config/plugins/six-atmospheres && git pull
```
