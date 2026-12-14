# 3D 模型 → 跑者精灵图

部落冲突的做法：先做 3D 模型和动作，再从固定机位渲染成 2D 帧，所以光影统一、动作顺滑。

## 1. 准备模型（在你的电脑上）

1. 出一张 A 字站姿的正面图（手臂离开身体、脚完整、白底）。
2. Hi3D：图生 3D，带贴图，导出 FBX。
3. **先瘦身再上传**：Hi3D 导出的模型约 200 万个面、带 4 张 8K 贴图，Mixamo 会拒收。运行
   `python art/runners/render3d/prep_hi3d.py --in Hi3D导出.fbx --out jogger_for_mixamo.fbx`：站直、缩放到 1.75 米、减到 3 万个面、只留 2K 颜色贴图，文件从约 96 MB 降到约 3.5 MB，并输出正面 / 侧面预览图。
4. Mixamo（mixamo.com，免费）：上传 FBX，放好下巴、手腕、手肘、膝盖、裆部的点，自动绑骨。动画选 **Running**，勾选 **In Place**；下载 **FBX Binary**、**With Skin**、30 fps。

## 2. 渲染（需要 Python 3.11 和 `pip install bpy pillow numpy scipy scikit-image`）

```
python art/runners/render3d/render_runner.py --in jogger_running.fbx --kind jogger --out art/runners3d
python3 art/runners/render3d/make_skins.py art/runners3d/jogger.png
python3 art/runners/render3d/soften_ink.py art/runners3d/jogger.png
echo '["jogger"]' > art/runners3d/index.json
```

`render_runner.py` 用 Blender（bpy，不需要显卡）：正交相机侧面朝右、稍微转向镜头并略微俯视，卡通着色（默认不加 3D 黑描边），渲染一个完整跑步循环的 16 帧，记录每帧胸口位置。`make_skins.py` 生成浅、中、深 3 种肤色，并把每格缩到 160 像素（游戏里实际画约 90 像素高，`--cell` 可改）。如果动作里带着向前位移（没勾 In Place），渲染脚本会自动抵消，并把测出来的步幅写进 JSON 的 `cycle`，脚不会打滑。

可调参数：`--sun`（主光强度，默认 3.6；草帽、白衣服这类浅色贴图发白时调低）、`--emit`（平光强度，默认 0.8）、`--rim`（背光强度，默认 0 即不加；黑色角色用它勾出边）、`--yaw`（镜头转向正脸的角度，默认 28）、`--pitch`（俯视角，默认 14）、`--outline`（3D 黑描边粗细，默认 0 即不加）、`--frames`（帧数，默认 16）、`--size`（每帧像素，默认 256）、`--action`（动作名里包含的字，默认 run）。

## 多方向（跑道不是左右方向时，人物朝向跟着跑道转）

加 `--dirs E,NE,N,SE,S` 就从 5 个方向各渲染一行：右、右上（背影偏右）、正上（背影）、右下（正面偏右）、正下（正面）。游戏把右边三个方向镜像成左、左上、左下，所以一共 8 个方向。相机绕着人物转，灯光跟着相机一起转，所以每个方向光都从屏幕同一侧打过来；侧面那一行和以前一样（转向镜头 `--yaw` 度），越往正上、正下这个转角越小。JSON 里多一个 `dirs`：每个方向的角度、这一面看不看得到胸口（看到背影时不贴号码布）、号码布的前后偏移系数，以及这个方向每帧的胸口位置。

之后的 `make_skins.py`、`shrink_atlas.py`、`soften_ink.py` 照常运行，多行图集也能处理（加肤色后的行顺序是：方向 1 的浅、中、深，方向 2 的浅、中、深……）。

现在 7 个 3D 角色都是 5 个方向。重做全部角色的命令（FBX 放在 `fbx/` 里；Boss 的参数和下面各节一样）：
```
python art/runners/render3d/render_runner.py --in fbx/Running.fbx --kind jogger --dirs E,NE,N,SE,S --out art/runners3d
python art/runners/render3d/render_runner.py --in fbx/Running_Jump.fbx --kind endurance --dirs E,NE,N,SE,S --stride 0.75 --out art/runners3d
python3 art/runners/render3d/make_skins.py art/runners3d/jogger.png art/runners3d/endurance.png
python3 art/runners/render3d/soften_ink.py art/runners3d/jogger.png art/runners3d/endurance.png
```
最后把每个图集另存一份 WebP（`Image.open('jogger.png').save('jogger.webp', quality=90, method=6)`），并在 JSON 里写 `"img": "jogger.webp"`：游戏只下载 WebP（比 PNG 小 60%～80%），PNG 留作重跑 `soften_ink.py` 的原图。手调过的 `cycle`、`bibFwd`、`bibDown` 重渲后要抄回新 JSON。

## 3. 描边：`soften_ink.py`

游戏里跑者只有约 35–45 像素高，粗黑描边和它在身体内部留下的黑褶（手臂贴着躯干、两腿交叉处）会糊成一团，跑者一多就连成一片黑。所以渲染时不再加 3D 描边，最后一步由 `soften_ink.py` 在 2D 上补一圈细描边，颜色取它挨着的身体部位的深色（部落冲突、王国保卫战的做法），不用纯黑。

```
python3 art/runners/render3d/soften_ink.py art/runners3d/jogger.png
```

对已经带粗黑描边的老图也能用：它会认出接近纯黑的墨线，身体内部的墨线用旁边的颜色填掉，外圈的去掉再换成细描边。原图另存为 `<种类>.ink.bak.png`（不进仓库），重跑时总是从原图开始，可以放心改参数再跑。可调：`--line`（描边宽度，图集像素，默认 1.7）、`--dark`（描边亮度为身体颜色的几成，默认 0.38）、`--ink`（多暗算墨线，默认 42）、`--lift`（身体整体提亮，默认 1.06）。

## Boss：Yawn（草帽猫 Nox）

```
python art/runners/render3d/render_runner.py --in Strawhat_Cat.fbx --kind yawn --action run_inplace --out art/runners3d --sun 2.4 --emit 0.5 --rim 3
# 缩到每格 200 像素（不做肤色），再补描边；--ink 0：黑猫的毛不能当成墨线去掉
python3 art/runners/render3d/soften_ink.py art/runners3d/yawn.png --ink 0
```
其中缩放一步用 `shrink_atlas.py`：
```
python3 art/runners/render3d/shrink_atlas.py art/runners3d/yawn.png --cell 200
```

## Boss：Slimo（黏液国王，king）

```
python art/runners/render3d/render_runner.py --in Mutant_Walking.fbx --kind king --out art/runners3d
python3 art/runners/render3d/shrink_atlas.py art/runners3d/king.png --cell 200
python3 art/runners/render3d/soften_ink.py art/runners3d/king.png --ink 0
```
然后把 `king` 加进 `art/runners3d/index.json`，并在 `tools/script.js` 的 `BOSS3D_SC` 里写上高度倍数。其他 Boss 照这个做。

## Boss：Chuckles（笑声，shiti）

自定义舞蹈骨骼（不是 Mixamo），动画 Traveling Twirl 一圈 110 帧，所以多渲染几帧，转圈才不跳：
```
python art/runners/render3d/render_runner.py --in Shiti_DanceWalk.fbx --kind shiti --frames 24 --out art/runners3d
python3 art/runners/render3d/shrink_atlas.py art/runners3d/shiti.png --cell 200
python3 art/runners/render3d/soften_ink.py art/runners3d/shiti.png --ink 0
```

## Boss：Rocco（光头，lucas）

摩托车手，自制 5 根骨骼的骨架（`Vehicle`、`Frame and rider`、前后轴、`Chat bubble`），不是人形：动作 `Ride_WhatsUp` 里只有车轮在转（57 帧一整圈，28 帧半圈，轮子对称所以半圈看不出接缝）。FBX 里带一个对话气泡网格，用 `--hide dialogue` 不渲染它；`--f0 1 --f1 29` 只渲半个周期，16 帧就是一个完整循环，不重复。没有胸骨，所以 `chest` 为空（Boss 本来就不贴号码布）。车轮半圈 ≈ 0.66 个车手加车的高度，所以 `cycle` 手动写 0.66，轮子才不打滑。
```
python art/runners/render3d/render_runner.py --in Lucas_WhatsUp.fbx --kind lucas --action ride --hide dialogue --f0 1 --f1 29 --out art/runners3d
python3 art/runners/render3d/shrink_atlas.py art/runners3d/lucas.png --cell 200
python3 art/runners/render3d/soften_ink.py art/runners3d/lucas.png --ink 0
```

## Boss：Aurum（金王，gilg）

自制人形骨架（23 根骨骼，手上有 `Brush socket` 绑着一把大号刷子）。动作用 `BrushRun_InPlace`（原地跑，60 帧循环）；步幅 `cycle` 1.723 是用 `BrushRun_Forward` 测出来的（向前跑的版本，渲染脚本会算出位移并写进 JSON），再手动抄到原地版的 JSON 里。
```
python art/runners/render3d/render_runner.py --in Ryan_BrushRun.fbx --kind gilg --action inplace --out art/runners3d
python3 art/runners/render3d/shrink_atlas.py art/runners3d/gilg.png --cell 200
python3 art/runners/render3d/soften_ink.py art/runners3d/gilg.png --ink 0
```
两个 Boss 都要加进 `art/runners3d/index.json` 和 `tools/script.js` 的 `BOSS3D_SC`。`render_runner.py` 新增的选项：`--hide`（不渲染名字里含某些字的网格）、`--f0` / `--f1`（手动指定一个循环的起止帧）。

## 动作快慢、脚打滑：`cycle` 和 `--stride`

游戏按跑者在跑道上走过的距离推进动画帧：每走 `cycle` 个身高（JSON 里的值）播完一轮。所以：

- **`cycle` 要按落地的脚算，不能按臀部算。** 跑步时有一段在空中，落地那只脚扫过的距离比臀部位移短；按臀部算，游戏里脚会往前滑。渲染脚本现在用落地脚（脚尖骨骼）扫过的距离来写 `cycle`，并打印出来（`planted foot sweeps … m per cycle`）。
- **速度慢的跑者配大跨步动画，会变成慢动作。** 例：耐力跑者速度 42，原版 Running Jump 每轮要走 1.66 个身高，游戏里只能以原速一半左右播放。`--stride 0.75` 把整段动作（每个关节的摆动、臀部位移）朝它的平均姿势收拢到 75%，步子变小、节奏变快，现在约为原速 72%，和慢跑者（约 68%）一致。收得太多（0.6 以下）会变成蹲着跳，不像跑。
- 算法：一轮动画每秒播 `速度 ÷ (cycle × 40 × 体型)` 轮；动画原本一轮的时长看 FBX 的帧数（30 帧/秒）。两者之比在 70%～100% 之间看起来最自然。
- `--anim 其他.fbx`：从另一个 FBX 借动画（两个 Mixamo 角色骨骼名相同，可以互借；臀部位移按骨骼大小自动换算）。

## 雨衣跑者（rain）

自定义骨骼的 GLB（`Toe.L`/`Toe.R` 脚尖骨骼，雨衣下摆单独有骨骼），动画 Rain_Run 是原地跑：
```
python art/runners/render3d/render_runner.py --in RainRunner_Rig.glb --kind rain --dirs E,NE,N,SE,S --size 320 --out art/runners3d
python3 art/runners/render3d/make_skins.py art/runners3d/rain.png --cell 200
python3 art/runners/render3d/soften_ink.py art/runners3d/rain.png --line 2.13
```
雨衣跑者用每格 200 像素（其他跑者是 160）：160 的图在 2 倍屏电脑上几乎是 1:1 甚至略放大地画出来，雨衣上的细节会糊成色块；200 的图画的时候是缩小的，清楚得多。代价是图在内存里约 38 MB（160 的约 25 MB）。240 更清楚一点点，但要约 55 MB，手机上不划算。描边宽度要跟着格子大小按比例放大（1.7 × 200 / 160 ≈ 2.13），屏幕上才一样粗。
然后转成 `rain.webp`，JSON 里写 `"img": "rain.webp"`，把 `rain` 加进 `index.json`。原地跑的动画臀部不往前走，`cycle` 照样按落地脚往后扫的距离量（这里 1.048 个身高）；速度 52 时正好按动画原速播放。

## 弹簧鞋跑者（hop，图名 spring）

```
python art/runners/render3d/render_runner.py --in SpringRunner_Rig.fbx --kind spring --dirs E,NE,N,SE,S --size 320 --stride 1.7 --out art/runners3d
python3 art/runners/render3d/make_skins.py art/runners3d/spring.png --cell 200
python3 art/runners/render3d/soften_ink.py art/runners3d/spring.png --line 2.13
```
原动画是原地的弹簧小碎步，一轮（两步）1.2 秒，落地脚每轮只往后扫 0.66 个身高；他速度 62（最快的跑者之一），按原幅度要 2.8 倍速播放才不打滑。`--stride 1.7` 把动作幅度放大到 1.7 倍（大于 1 就是放大），每轮前进 1.01 个身高，游戏里每秒约 3 步，正常跑步的步频。放到 2.0 身体会往后仰得太多。

动画自己会上下弹，所以 `tools/script.js` 里给手绘弹簧鞋跑者加的「每步小弹跳」在用 3D 图时关掉了，跳过障碍时的大跳（`hopT`）保留。
