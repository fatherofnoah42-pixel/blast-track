# 3D 渲染的跑者

这里放用 3D 模型渲染出来的跑者精灵图。`index.json` 里列出的跑者（比如 `["jogger"]`）会用这里的图代替手绘的 5 帧跑者；没列的照旧用手绘图。

每种跑者两个文件：

- `<种类>.png`：16 帧跑步循环横排，3 行是 3 种肤色
- `<种类>.json`：格子大小、脚底点、每帧胸口位置（号码布贴在这里）、角色像素高度

种类名：`jogger` 慢跑者、`endurance` 耐力跑者、`rain` 雨衣跑者、`spring` 弹簧鞋跑者、`headphone` 降噪耳机跑者、`whale` 巨鲸。

Boss 也可以用这里的 3D 图：把 Boss 的 id 列进 `index.json`，并在 `tools/script.js` 的 `BOSS3D_SC` 里写上它画成普通跑者的几倍高。Boss 图只有 1 行（没有肤色变化），每格 200 像素；图没加载完时照旧画矢量小人。现在有：`yawn`（Nox，草帽黑猫，原地跑）、`king`（Slimo 黏液国王，红眼光头怪，Mutant Walking）、`shiti`（Chuckles 笑声，粉色长裙女士，边走边转圈，24 帧），都是 1.5 倍高。`lucas`（Rocco，骑摩托的光头，原地骑车，车轮转）和 `gilg`（Aurum，拿大刷子的画家，原地跑）也是 1.5 倍高，`cycle` 分别是 0.66 和 1.723。

制作方法见 `art/runners/render3d/README.md`。JSON 里可以手动微调：`cycle`（跑一个循环前进几个身高，默认 1.1，脚打滑时调它）、`bibFwd` / `bibDown`（号码布前后、上下偏移，按身高比例）、`bibScale`（号码布大小）。
