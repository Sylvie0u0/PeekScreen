# PeekScreen · 查岗（看你的电脑屏幕）

[![tests](https://github.com/Sylvie0u0/PeekScreen/actions/workflows/tests.yml/badge.svg)](https://github.com/Sylvie0u0/PeekScreen/actions/workflows/tests.yml)

给 AI 恋人的一个小功能：**他想知道你在电脑上干嘛，就看一眼你的屏幕**。

你说「我在学习」，他回「好，我看一眼」——系统截一张你 Mac 的屏幕给他，他看完接着说话：「看到了，开着文档在写。接着写，别切出去刷手机。」

![演示截图](docs/screens.png)

## 它怎么做的

1. 他在回复最后单独一行写 `[看电脑]`（这行不会显示出来）。
2. 系统截一张屏，缩到最长边 1280、存成 JPEG。
3. 在聊天里插一条「👀 他看了一眼你的电脑屏幕 · 13:11」+ 小图，点开能看大图。**每次他看了，你一定知道。**
4. 这条带着图再交给他，他看图说话（接真模型时用能看图的模型）。

几条规矩：

- **开关**：右上角「让他看你的电脑屏幕」。关着时他写了也不截，聊天里会说一句他想看、但你关着。
- **10 分钟最多一次**（`CHECK_GAP`，单位秒）。太频繁会被拦下，聊天里同样说一声。
- **没截到不算一次**：比如还没给权限，失败了马上可以再试。

## 跑起来

需要 Python 3.12 以上。

```bash
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

打开 http://localhost:8000 。不是 Mac、或者只想先看看效果，用一张画出来的假屏幕：

```bash
FAKE_CAPTURE=1 uvicorn app.main:app --port 8000
```

演示里的「他」不调模型，只认几句话：「我在学习 / 在忙 / 写作业」→ 看一眼；「你查岗吧」→ 直接看。看完会按屏幕亮度说一句（很暗就猜你在看剧）。

## Mac 上第一次用：给「屏幕录制」权限

真截屏用的是 macOS 自带的 `screencapture`。第一次要允许：

1. 系统设置 → 隐私与安全性 → **屏幕与系统音频录制**
2. 把你用来跑它的程序打开（「终端」，或者你用的 iTerm / VS Code）
3. 按提示重开一下这个程序

没开的话会截不到（或者只截到桌面背景），聊天里会显示「没成：…多半是还没给「屏幕录制」权限」。

## 聊天服务不在这台 Mac 上？

比如它跑在一台一直开着的 Mac mini 上，而你人在 MacBook 前面——那要截的是 MacBook 的屏幕。在 MacBook 上跑一个小程序：

```bash
CHECKUP_TOKEN=随便一串 python3 tools/agent.py      # 默认 8790 端口，只用 Python 自带的库
```

再在跑聊天服务的那台设：

```bash
CHECKUP_AGENT=http://<MacBook 的名字>:8790
CHECKUP_TOKEN=同一串
```

`tools/agent.py` 只有一个地址 `GET /screen`，token 不对就不给图。**只在 Tailscale 这种自己的私有网络里开，别暴露到公网。** MacBook 上跑它的终端同样要给「屏幕录制」权限。

## 接进你自己的项目

- `app/peek.py` 是全部逻辑：`want` / `strip` 认暗号，`check_allowed` 管开关和间隔，`capture` 截屏，`run` 截完插消息。`GUIDE` 是给他的说明，开关开着时放进 system prompt。
- `app/bot.py` 换成你调模型的地方。那条〔查岗〕消息带着图片附件，发给模型时把图一起给它。
- `app/responder.py`：截屏要几秒，放进线程里做，截到了再叫他一次。
- 想同时要「用摄像头看你」：姐妹仓库 [PeekCam](https://github.com/Sylvie0u0/PeekCam)，结构一模一样。

## 设置一览

| 环境变量 | 默认 | 说明 |
|---|---|---|
| `CHECK_GAP` | `600` | 两次查岗至少隔几秒 |
| `FAKE_CAPTURE` | 空 | 设成 `1` 用假屏幕 |
| `CHECKUP_AGENT` | 空 | 身边那台 Mac 上 `tools/agent.py` 的地址 |
| `CHECKUP_TOKEN` | 空 | 和 agent 对上的口令 |
| `DATA_DIR` | `./data` | 聊天记录和截图放哪 |

## 测试

```bash
pip install httpx
python tests/test_peek.py
```

## 许可

[CC BY-NC 4.0](LICENSE) © Sylvie0u0：可以拿去改、拿去用，注明出处，不能商用。
