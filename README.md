# 數學備課包 math-prep-pack

給國中小數學老師（特教、一般班都可以）的 AI Agent Skill：說一個單元，或拍一張卷子，做出一堂課的教材。

**全班上同一題，不同的只有鷹架。** 老師在黑板講同一題，每個學生手上的提示不一樣，解答共用一份。

| 教材 | 長什麼樣子 |
|---|---|
| 互動簡報（HTML） | 猜一猜 → 例題一格一格選，選錯有回饋 → 抓錯誤 → 練習對答案 → 記起來；單一檔案，沒網路也能投影 |
| 課堂學習單（Word） | 正面「跟老師一起做」（可以不要），背面 6 題練習，分 ●填格、▲提示第一步、■自己寫，附教師版 |
| 回家作業（Word） | 2 題今天教的＋4 題依弱點（抓錯 → 填格 → 提示 → 自己寫），附解答 |
| 課前小考（Word） | 3 題上一節教的＋2 題自己不熟的，一張 A4 裁兩份，附解答 |

- 每一步都用程式驗算，算錯、沒約分、題目重複都不會出檔。
- 算式是 Word 原生格式，拿到後可以直接點進去改。

適用 Claude Code、Codex、Gemini CLI 等能讀 `SKILL.md` 並執行指令的 Agent。

## 安裝

需要 Windows、Microsoft Word 和 [Python](https://www.python.org/downloads/) 3.9 以上。

1. 把整個資料夾放進 Agent 的 skills 資料夾（Claude Code：`~/.claude/skills/math-prep-pack`）。
2. 安裝套件：
   ```bash
   cd math-prep-pack
   pip install -r requirements.txt
   ```
3. 安裝免費字型 [芫荽 Iansui](https://fonts.google.com/specimen/Iansui)。

## 使用

對 Agent 說：

> 用數學備課包，我明天要教分數的加減

或是貼一張卷子的照片：

> 這張卷子做成備課包，不用概念講解

它只會先問你要不要概念講解、要做哪幾樣，接著直接做好給你，再照你的意見改。

上完課說一句「甲通分的時候分子忘了乘」，就會依這個弱點出他的回家作業和下一堂小考。請用代號，不要寫學生姓名。

## 目前做得到的範圍

整數、小數、分數、帶分數、次方、絕對值的計算，以及一元一次方程式。幾何、統計圖、不等式、二元一次方程式還不支援。

應用題的題意程式驗不出來，上課前請自己看過一遍。

## 自己跑腳本

`examples/` 有兩份自編範例，安裝好就能直接試：

```bash
python scripts/build_pack.py examples/分數的加減.json --out out
python scripts/build_pack.py examples/兩步驟移項.json --out out/2
python scripts/check.py out preview
```

`lesson.json` 的寫法見 [references/lesson-format.md](references/lesson-format.md)。

## 授權

見 [LICENSE](LICENSE)。範例題目為自編，不含課本內容；用課本或考卷做出來的教材，請留在自己的課堂使用。
