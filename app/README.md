# 生活词汇本 · 学习 app

一个用 Claude 网页应用（Artifact）运行的背词工具，词来自本仓库的 `分类词库/分册/`。

- 每天从选定的分册出新词，加上按 1、3、7、14、30、60、120 天间隔到期的复习。
- 卡片显示读音、美式易读、读法理解、中文和口语例句，都来自词库本身。
- 只有点“问 Claude”时才调用 Claude（用的是自己的 Claude 套餐额度），问过的问题会保存，可在“记录”页复制为 Markdown。
- 学习进度和提问记录保存在 Artifact 自带的存储里，不在本仓库。

## 词库更新后同步

```bash
python3 tools/build_study_data.py   # 生成 app/vocab.json
```

然后把 `app/index.html` 和 `app/vocab.json` 重新发布到同一个 Artifact。进度按单词（小写）记录，新增的词会自动作为新词出现，已学的不受影响。
