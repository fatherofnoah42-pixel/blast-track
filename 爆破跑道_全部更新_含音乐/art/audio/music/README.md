# 背景音乐（分层循环）

放四个循环和 `stems.json`，游戏就会用它们替换代码合成的音乐；没有这些文件时继续用合成音乐。

| 文件 | 什么时候播 |
| --- | --- |
| `between.mp3` | 开波前、波次间歇 |
| `wave.mp3` | 普通波 |
| `boss.mp3` | Boss 波 |
| `frenzy.mp3` | 燃脂模式（连杀触发） |

生成方法：把四段音乐（比如 ACE-Step 生成的 WAV，顺序同上）交给

```
python3 art/audio/make_music.py between.wav wave.wav boss.wav frenzy.wav --bpm 126
```

它会找出真实速度、节拍和小节线，挑一段首尾接得最顺的 16 小节做循环，接缝处做 30 毫秒交叉淡化，响度统一到约 -20 LUFS，写出上面四个 MP3 和 `stems.json`。游戏在下一个小节线切换，半小节交叉淡化；大爆炸和 Boss 倒下时音乐会短暂压低。整体混音在繁忙的波次里约 -18 LUFS（手机标准）。
