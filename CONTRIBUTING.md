# 协作约定

以下是小组建议流程，不是课程额外要求，也不代表已配置强制分支保护。

## 一次改动一个小任务

1. 在 Issues 中用「协作任务」模板记录目标、负责人和完成标准，或先在组内认领。
2. 从最新 `main` 新建分支，例如 `docs/bidding-reasons`、`research/topic-scan`；确定题目后可用 `feat/...`、`fix/...`。
3. 只提交这次改动涉及的文件，推送分支并创建 Pull Request（PR）。
4. 请另一位组员检查内容；确认后合并，再更新本地 `main`。

```sh
git switch main
git pull --ff-only
git switch -c docs/bidding-reasons
# 编辑后，先检查差异；下列文件名仅为示例。
git diff
git add docs/bidding.md
git diff --cached
git commit -m "docs: draft bidding reasons"
git push -u origin docs/bidding-reasons
```

随后在 GitHub 打开该分支的 PR。也可以使用 GitHub 网页编辑文件，并选择新分支提交。遇到冲突时先协调共同编辑的段落，不覆盖别人尚未合并的工作。

## 写作与实验记录

- 未确认的内容写「待确认」，不要把候选方向写成已选题目。
- 论文结论、数据规模、算力与运行结果附来源，区分实测、估计和设想。
- 更新 [贡献与 AI 使用记录](docs/activity-log.md)，便于最终报告准确披露。
- 文档改动检查链接、日期、占位符和原始要求；代码加入后再补适用的运行说明与检查。

## 文件管理

- 提交源代码、文字材料和小型可复现配置；原始数据、模型权重、运行缓存等保留在合适的外部存储中，记录获取方式。
- API key、令牌、密码和个人 `.env` 文件不进 Git；需要环境变量时提供不含真实值的 `.env.example`。
- Notebook 分享前移除敏感输出和无用的大型输出；保留必要的结果与复现说明。
- 修改 `.gitignore` 前先查看将被纳入的文件；现有 `pilot_46b/` 如需共享，应单独整理和复核。

## 加入成员

仓库所有者在 GitHub 的 Settings → Collaborators 中邀请组员，协作开发通常需要 Write 权限。邀请需要明确的 GitHub 用户名；成员接受后再 clone。当前不假设任何组员已经获得权限。
