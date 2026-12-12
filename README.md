# 爆破跑道 · Blast Track

FSL 公会塔防原型：STEPN 跑者冲过你的领地，你用易拉罐、香蕉皮、洒水器、洒水车、鞋盒无人机、广场舞音响、休闲诱惑站 7 个装置家族（外加经济建筑矿机）让他们摔倒退赛。支持中文 / English / Français，电脑（横屏、快捷键）和手机都能玩。

- **第一章「创世纪 · 2008–2010」**：6 关 + 章节地图，跟着剧情从比特币白皮书走到价值溢出事件，每关结束收一张知识卡。第 1 关是 10 波的教学关，其余 5 关各 20 波。第一次打开时，「开始第一关」直接进第 1 关剧情，不经过章节地图。
- **前几分钟**：第 1 关先只有易拉罐；第 3 波守住后广场舞音响加入，区块君送 150 GST，台词教玩家把音响放在易拉罐旁边打出第一个组合「当头一罐」。之后每关都能用音响（第 4 关不再有新装置，换成新对手）。关卡数据里的 `unlockAt` 控制关卡中途解锁的装置和赠送的 GST。
- **矿机**：比赛中按算力占比抢区块，挖到区块得「聪」并开一次三选一；全网算力会随难度调整上涨。
- **组合**：湿、滑、辣、冻、懵、热六种状态叠在同一个跑者身上会触发碎冰、冷热冲击、水上漂、蒸汽、蹦迪、当头一罐、脸着地等组合，首次触发收入图鉴。
- **组合预览**：选中空地时，地图上用虚线连到能配合的已放装置，并标出「音响 → 当头一罐」；建造列表里能组合的装置带 ✦ 标记和「＋易拉罐投手 → 当头一罐」说明。选中装置时，面板列出它能参与的每个组合，以及现在是「已和某装置连上」「在射程重叠处放某装置」还是「先升到某一级」。判断方法：两个装置的射程圈里有同一段跑道。第一次连上某个组合时会飘字「组合就位」。配对表在 `tools/script.js` 的 `COMBO_PAIRS`，诱惑站要有「烧烤摊」、矿机要有散热路线才算数（`COMBO_NEED`）。图鉴里没触发过的组合直接写出需要哪两种装置。
- **克制型跑者**：雨衣跑者不怕洒水器和洒水车，弹簧鞋跑者跳过香蕉皮（被音响弄懵时除外），降噪耳机跑者不怕音响，巨鲸削弱小伤害。逼玩家混搭装置，首次遇到会弹出说明并收入图鉴。
- **跑者美术和号码布**：6 种跑者用手绘精灵图（`art/runners.webp`），带跑步动画（腿和手臂绕髋、肩摆动，身体随步伐起伏），每人随机 3 种肤色，肤色只影响外观。从第 3 波起会出现两种号码布变体：绿号码布（脚下绿圈）有 20% 概率躲开装置攻击、体力少两成；红号码布（脚下红圈）速度和体力各 +20%，但减速和诱惑站对他的效果多一半，装置也优先打他。出现概率和各项倍率都在配置表「全局」页（`bib` 开头）。跑者始终面朝跑步方向。
- **洒水器和洒水车**：两种独立装置。洒水器固定在原地持续喷水；洒水车会自己开，以停车位上的消防栓为中心，在「活动范围」内追着跑者喷水，更灵活也更贵；它只在跑道边的草地上开，不会开上跑道（离跑道的距离由配置表「全局」页 `truckTrackGap` 控制）。洒水车要靠成就「浇透全场」解锁：用洒水器累计淋湿 300 名跑者（跨局累计，配置表 `truckWet` 可改），解锁后凡是能用洒水器的关卡都能造洒水车。车的图是 `art/tower.truck.png`。
- **鞋盒无人机**：设好投递区后，无人机飞过去一次，之后一直在投递区上空盘旋、从那里直接投鞋盒，不再每投一次就往返发射台；改投递区时直接飞去新位置。
- **建塔图标**：建塔菜单用 `art/icon.tower.<装置>.png`（贴纸风格，128 × 128），由 `art/icons/make_icons.py` 从装置美术生成；换了装置美术后重新运行它即可。诱惑站和矿机还没有专属美术，它们的图标是用洒水器底座和音响机箱拼出来的。
- **关卡地图**：第 1 关「白皮书」（森林，一条长跑道）和第 2 关「创世区块」（雪地，两个入口各通一个终点，跑者轮流走两条跑道）用地图工坊做的地图，见下文「用地图工坊做关卡地图」；第 3～6 关仍用同一张手绘城市公园地图（S 形跑道穿过公园，上方商铺、两侧树带和下方围栏不能放装置）。电脑上横向显示，手机上旋转 90° 竖向显示；地图按比例铺满画面，长边两头会裁掉一点。
- **自由摆放**：地图按 20 × 20 的格子划分，跑道、树和石头以外的格子都能放装置；每种装置占 N × N 格（大多 2 × 2，诱惑站和矿机 3 × 3，配置表「装置」页可改）。
- **打击感**：所有命中、击倒、组合、爆炸都走同一个分级反馈 `feedback(档位, x, y)`，分小 / 中 / 大三档（数值来自打击感 Skill：震屏「创伤值」0.12 / 0.32 / 0.75，顿帧 0 / 0.05 / 0.12 秒）。震屏幅度是创伤值的平方，轻击几乎不晃、重击才明显；顿帧有 0.22 秒的最短间隔，连续击倒不会变成卡顿，普通击倒不顿帧，只有金色、耐力、巨鲸、Boss、0.25 秒内三连杀和组合才顿。跑者被打中会闪白并挤压回弹，击倒时金币飞向右上角的 GST 计数器。按钮栏「震屏 强 / 弱 / 关」和「闪光 开 / 关」可调，系统开了「减少动态效果」时自动关闭。
- **声音**：音乐、音效、界面音分三条音轨，大爆炸和 Boss 倒下时音乐短暂压低。罐子命中、暴击、击倒、香蕉皮打滑、无人机落地、碎冰组合、金币入账和界面按钮用真实录音（`art/audio/sfx/`，Kenney 的 CC0 音效包，可免费商用），每次随机换一个版本并微调音高和音量，避免重复感；金币声随连杀越来越高。原来的合成音效保留作底层，录音加载不到时（比如直接双击打开 index.html）自动只用合成音。背景音乐可以换成分层循环，见 `art/audio/music/README.md`。整体响度在繁忙的波次里约 -19 LUFS（手机标准 -18 ± 2）。
- **攻击目标**：易拉罐、音响和带水柱的洒水器 / 洒水车，在装置面板里可选「最前 / 最后 / 最强 / 最近」。默认「最前」，保留原来的优先规则（重型目标、红号码布）。
- **装置面板**：电脑上只用右侧面板（选中装置或空地时面板会闪一下，位置在开波按钮下面），地图上不再弹浮窗；手机上是贴在屏幕底部的抽屉，选中的位置被挡住时页面会自动滚上去。装置下方的「2-2-0」等级标签只在选中或鼠标悬停时显示。新跑者说明卡放在地图上跑道最少的地方，不再盖住起点。
- **侧栏**：剧情关没拿到卡时不显示「本局构筑」；跑步加成模拟、跑道选择、配置表和美术导入收进最下面的「原型设置」折叠栏。
- **重开本关**：按钮栏的「↻ 重开本关」（电脑按 R）跳过剧情直接重来。
- **升级规则**：每个装置最多发展两条路线，都能先升到 2 级；先到 3 级的成为主路线，可升到 5 级（常规终局 5/2/0）；6 级专精变成 6/0/0，副路线移除，已花的钱抵扣 6 级费用。
- **经典模式**：原来的 15 波 + 每波神秘箱玩法，在章节地图里进入。

> 这是可玩原型，数值只用脚本机器人粗调过。局内 GST、聪和积分都只是原型里的链下数字，不和任何真实资产或代币挂钩。

**在线试玩：** `https://<你的 GitHub 用户名或组织>.github.io/<仓库名>/`（开启 GitHub Pages 后可用，见下文）

## 文件说明

| 路径 | 用途 |
| --- | --- |
| `index.html` | 游戏本体，直接用浏览器打开也能玩（要和 `vendor/` 文件夹放在一起） |
| `vendor/pixi.min.js` | PixiJS 8（MIT 开源许可，免费商用），WebGL 渲染。许可证原文在 `vendor/pixi.LICENSE.txt`。缺了它游戏会自动退回 Canvas 2D，照样能玩 |
| `config/blast-track-config.xlsx` | 配置表：装置、升级、敌人、波次、Boss、卡牌、地图、三语文字、美术资源，全部可改 |
| `tools/` | 生成 `index.html` 和配置表的源文件，只有改代码时才需要 |
| `art/tower.dart.*`、`art/shot.dart.*` | 易拉罐投手和飞行罐子的动画精灵图 + JSON，游戏默认自带 |
| `art/runners.webp` | 跑者精灵图：6 种跑者 × 3 种肤色 × 5 帧跑步动作，加上号码布。由 `art/runners/gen_runners.py` 从原画 `art/runners/ref/runners_ref.png` 生成（需要 Pillow、numpy、scipy、scikit-image），它会同时更新 `tools/script.js` 里的 `RUNNER_RIG`，之后运行 `tools/build.sh`。髋、肩关节点和摆动幅度在 `art/runners/rig.py` |
| `art/audio/sfx/` | 音效录音（MP3），来自 Kenney 的 Impact / Interface / RPG 音效包，CC0。`art/audio/make_sfx.py` 记录了每个游戏音效对应哪个原始文件，可重新生成 |
| `art/audio/music/` | 分层背景音乐（四个循环 + `stems.json`），由 `art/audio/make_music.py` 从生成的音乐里自动切循环 |
| `art/runners3d/`、`art/runners/render3d/` | 3D 渲染跑者：Hi3D 模型 + Mixamo 跑步动作 → Blender 渲染成 16 帧卡通描边精灵图（3 种肤色、号码布跟着胸口走）。`art/runners3d/index.json` 里列出的跑者用 3D 图，其余照旧用手绘图。步骤见 `art/runners/render3d/README.md` |
| `maps/` | 地图工坊做的关卡地图：`<关卡编号>.json`（地图文件）+ 同名 `.jpg` / `.png`（地图预览图，当背景），见下文 |
| `art/can-tosser/` | 易拉罐投手的部件图（底座、投臂、罐子、轴盖）和动画脚本。改 `gen_can_anim.py` 里的 `FIRE` / `IDLE` 表再运行 `python3 gen_can_anim.py`（需要 Pillow、numpy），就能重新生成上面的精灵图 |

## 用地图工坊做关卡地图

关卡地图用「STEPN 地图工坊」画（地图编辑器），游戏直接读它导出的文件：

1. 在地图工坊里画好地图，点 **导出 → 地图文件 .json** 和 **导出 → 地图预览 .png**。
2. 两个文件都改名为关卡编号，放进 `maps/`：比如第 3 关就是 `maps/c1l3.json` 和 `maps/c1l3.png`（也可以先转成 `.jpg`，文件小一半）。
3. 运行 `python3 tools/map_blocks.py c1l3`，找出背景图上的装饰（见下）。
4. 在 `tools/script.js` 的 `CH1` 里把这一关的 `map:'park'` 改成 `map:'c1l3'`，运行 `tools/build.sh`。

游戏从地图文件里读这些：
- **跑道**：每个入口沿着道路走到终点，算一条跑道；有分岔时按道路的「权重」分配跑者，多个入口平分跑者。入口或终点靠近地图边时，跑者从画面外跑进来、跑出画面。
- **不能放装置的地方**：地标、标了「不可建造」的物件（树、石头、房子等）、河流和湖泊，以及背景图上画的所有装饰（见下）。跑道本身也不能放。
- **背景**：用地图预览图。没有预览图时，游戏会用简单画风把地形、道路、地标和起终点画出来，照样能玩。
- 不读：地图文件里的波次、预算和测试塔。波次和起始 GST 仍由游戏的关卡数据决定（`tools/gen20.py` 和 `CH1`）。

**背景图上的装饰**：地图工坊画预览图时会自动铺上树、灌木、石头、印章等装饰，这些不在地图文件里。所以要多跑一步 `python3 tools/map_blocks.py <关卡编号>`（需要 numpy、scipy、scikit-image、Pillow）：它从背景图里找出装饰（有轮廓、阴影、颜色和平地不一样的地方；小石子、小花点不算），写成 `maps/<关卡编号>.blocks.png`（一个像素代表地图上 10 × 10 像素，黑 = 不能放）。识别结果的预览（装饰涂红）存在 `/tmp/<关卡编号>.blocks.jpg`，看一眼对不对；不对的地方可以直接在 PNG 上用黑 / 白涂改再重新构建（重跑脚本会覆盖）。城市公园的背景也用同样的方法生成了 `maps/park.blocks.png`。游戏里一个格子只要中心或四个角附近有装饰就不能放，装置不会压到树边上。

地图工坊的地图是 1500 × 850，比游戏画面宽一点，所以左右两头各裁掉约 40 像素（手机竖屏是上下两头），重要的东西别贴着最边上放。

## 渲染：PixiJS（WebGL）

地图、跑者、装置和界面文字照旧用 Canvas 2D 画在 `#cv` 上；PixiJS 只负责发光特效（闪光、火花、冲击波），画在叠在上面的一张透明 WebGL 画布里，由浏览器以加光方式（CSS `mix-blend-mode: plus-lighter`）叠到画面上，中间不做任何拷贝，所以几乎不增加开销。游戏里所有 `burst()`（粒子迸发）和 `ring()`（冲击圈）都会自动带上对应的光效，罐子命中也有命中闪光。爆炸留下的焦痕画在 2D 地图层上（跑者下面），纯 Canvas 模式也有。震屏是平滑抖动，大爆炸时画面轻微推近，两层同步。

- **自动退回**：浏览器不支持 WebGL、加载失败、或者 WebGL 在这台设备上跑得慢（比赛中前 5 秒低于 38 fps），游戏会自动改用原来的 Canvas 2D 画法，并在这台设备上记住。
- **手动切换（测试用）**：网址后面加 `#canvas` 强制用 Canvas 2D，加 `#webgl` 强制用 WebGL（都会在这台设备上记住）。
- **看帧率**：网址后面加 `#fps`，左下角显示当前渲染方式、帧率，以及每帧耗时拆分：logic（游戏逻辑）、2D（Canvas 绘制）、GL（WebGL 特效）、UI（侧栏界面）。两个可以合起来写，比如 `#fps-canvas`、`#fps-webgl`。
- 特效代码在 `tools/fx_pixi.js`，游戏里调用它的地方都写作 `FX.xxx(...)`。

## 自动试玩与检查（维护者）

`tools/playtest/` 里是自动试玩脚本，每次改完代码跑一遍（需要 `pip install playwright pillow`）：

- `python3 tools/playtest/play.py`：在电脑 / 手机两种尺寸、WebGL / Canvas 两种画法下各打 4 波，检查报错、点击能不能穿过特效层、帧率和每帧耗时、特效数量，以及打击感检查（两次大档反馈相隔 30 毫秒后顿帧能结束、震屏能归零）。结果和截图在 `tools/playtest/out/`。加 `--gif` 录动图，`--only desk-webgl --waves 2` 只跑一种。
- `python3 tools/playtest/wave_pressure.py --checker <路径>/td_curve_check.py`：用塔防 Skill 的曲线模型检查第一章 6 关的波次压力（每波需要的输出 ÷ 买得起的输出）。规格文件写在 `tools/playtest/specs/`。这个模型假设所有装置守同一段跑道，绝对数值偏高，所以脚本按「第 1 波 = 0.6」校准后看曲线形状：每关从第 1 波到最后一波涨了几倍、中间有几个喘息波（10 波的关卡按四分位点对齐）。
- `python3 tools/playtest/difficulty_bot.py --levels c1l3 --modes on --seeds 1,2`：难度机器人。2026-12 的波次表按它调过：每关最险的几波在最后三分之一，前三分之二不漏怪，第 6 关是全章最难的结尾。只用易拉罐建模的 `wave_pressure.py` 看不到克制型跑者，所以它显示第 6 关涨幅（约 3 倍）小于第 5 关（约 6 倍），因为第 6 关开局就更难；以机器人结果为准。检查器来自 [awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills)（Apache-2.0）。

这些都是机器人试玩，不代替真人试玩。

## 发布到网页（GitHub Pages）

1. 仓库页面 → **Settings** → **Pages**。
2. **Source** 选 **Deploy from a branch**，Branch 选 `main`，文件夹选 `/ (root)`，点 **Save**。
3. 等 1–2 分钟，页面顶部会出现网址，就是上面的「在线试玩」地址。

以后每次往 `main` 推送新的 `index.html`，网页会自动更新。

## 不改代码也能调游戏

- **改数值和名称：** 下载 `config/blast-track-config.xlsx`，用 Excel 或 Google 表格修改，导出为 .xlsx，在游戏页面底部点「导入配置表」。只对你自己的浏览器生效。
- **换美术图：** 把图片文件名改成资源编号（如 `tower.dart.png`、`boss.yawn.png`），在游戏页面点「导入美术图片 / 动画」，可一次选多张。编号、尺寸、锚点见配置表「美术资源」工作表。
- **装置动画：** PNG 精灵图 + Aseprite / TexturePacker JSON，规范和可直接导入的示例在 `art/template/`。子弹弹道在配置表「弹道」工作表里调。
- **让所有人都看到新配置：** 把改好的配置表交给维护者，由维护者重新生成 `index.html` 后推送（见下一节）。

## 维护者：重新生成 index.html

需要 Python 3 和 openpyxl（`pip install openpyxl`）。

```bash
cd tools
bash build.sh        # 重新生成 ../index.html 和 ../config/blast-track-config.xlsx
```

- 游戏逻辑和界面：`tools/script.js`、`tools/head.html`
- 内置数值：`tools/cfg_build.py`；地图坐标：`tools/maps.py`；手绘地图：图片 `tools/map_park.jpg`，跑道路线和禁放区写在 `tools/script.js` 的 `IMG_MAPS`（图片像素坐标）；章节波次：`tools/gen20.py`；三语翻译：`tools/trans.py`
- 第一章剧情、关卡波次、知识卡、组合和克制型跑者说明：写在 `tools/script.js` 里的 `CH1`、`REACT`、`FOES`（还没进配置表）；波次表由 `tools/gen20.py` 生成（每关默认 20 波，`n` 设波数，`span` 让短关卡也能涨到对应强度；每波体力倍率在 `HM`）
- 数值体检：配置表里的「数值体检·波次」是实时公式；「数值体检·装置」的估算来自 `tools/balance_model.py`，实测来自 `tools/sim_duel.mjs`（需要 `npm i playwright`，跑完会更新 `tools/balance_sim.json`，再运行 build.sh 写进配置表）

## 已知限制

- 字体来自 Google Fonts，导入配置表用到 cdnjs 上的读表组件。在访问不到这两个网站的网络里（例如中国大陆），游戏仍能玩，但会用系统字体，「导入配置表」也用不了。
- 开箱的 "Oh my God!" 用的是浏览器自带语音，不同设备声音不同，部分浏览器可能没有声音。
- 进度、导入的配置和图片都只保存在当前浏览器里。
- Boss 中 Lucas、Shiti、Jerry 以真人为原型，公开发布前请确认已获得本人同意。

---

## English

Blast Track is a tower-defense prototype for FSL guilds: STEPN runners dash through your turf and you trip them up with six device families (cans, banana-peel traps, sprinklers, shoebox drones, dance speakers, chill spots) plus the miner. Chapter 1 (2008–2010) is six short story levels through early bitcoin history, with a miner device that wins blocks (sats + a pick-one-of-three) and status combos between devices. Classic mode keeps the 15-wave Mystery Box run. UI in Chinese, English and French; desktop (landscape, hotkeys) and mobile.

- **Play:** enable GitHub Pages (Settings → Pages → Deploy from branch `main`, folder `/`), then open `https://<owner>.github.io/<repo>/`.
- **Tune without code:** edit `config/blast-track-config.xlsx`, then use "Import config" on the game page (applies to your browser only).
- **Rebuild:** `cd tools && bash build.sh` (Python 3 + openpyxl).
- **Animations:** PNG sprite sheet + Aseprite/TexturePacker JSON; spec and an importable example in `art/template/`.
- Balance is only bot-tested. In-game GST, sats and points are off-chain prototype numbers with no link to any real asset or token.
