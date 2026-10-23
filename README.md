# DATA8014 Group Project

DATA8014 · Fall 2026 小组项目协作仓库。**当前阶段：组队与 project bidding，topic 尚未确定。**

本组所属院校：**HKU**（已确认）。

| 本组节点 | 日期 |
| --- | --- |
| 组队与 bidding | 2026-10-25 |
| Proposal 与 presentation | 2026-11-04 |
| Final report 与 presentation | 2026-12-04 |

组队与 bidding 截止日期为 **2026-10-25（所有院校）**。具体截止时刻和提交入口待课程平台确认。每组 2–3 人，常规路径需排序三个首选方向，并为每个方向写 1–2 段兴趣与团队适配理由。详见 [课程要求摘要](docs/requirements.md) 和 [原始指南](ProjectGuidelines.pdf)。

## 从这里开始

| 文件 | 用途 |
| --- | --- |
| [团队信息](docs/team.md) | 补齐成员、院校、GitHub 账号和分工 |
| [候选方向](docs/topics.md) | 并列比较方向，记录证据和待确认事项 |
| [Bidding 草稿](docs/bidding.md) | 整理最终排序和每个方向的理由；目前不是可提交稿 |
| [课程要求](docs/requirements.md) | 查看提交要求、各校时间表和待核实事项 |
| [贡献与 AI 使用记录](docs/activity-log.md) | 为最终报告留存记录 |
| [协作说明](CONTRIBUTING.md) | 分支、Issue、Pull Request 的最小工作流程 |

## Bidding 前先完成

- [ ] 确认 2–3 名组员，填好团队信息，并让每位成员取得仓库访问权限。
- [ ] 确认 HKU 的提交入口及 10 月 25 日的具体截止时刻。
- [ ] 各成员填写候选方向的兴趣、已有基础、最小研究设想与资源条件。
- [ ] 集体确定 Top 3 排序，或自拟方向及两个给定备选方向。
- [ ] 写好每个方向的兴趣与适配理由，全组复核，按课程要求排版提交。

## 开始协作

仓库地址：<https://github.com/TianQijia/data8014-gp>。私有仓库的成员需先接受邀请，再运行：

```sh
git clone https://github.com/TianQijia/data8014-gp.git
cd data8014-gp
git switch -c docs/your-task
```

当前仅准备协作文档，不需要安装训练依赖。确定题目后，再按需要加入代码、实验配置和可复现的环境说明。

现有本地 `pilot_46b/` 是一个方向的探索实验，已通过 `.gitignore` 排除，未纳入初始共享内容。后续如选中该方向，再整理可复现代码和适合共享的结果。

仓库内的任务安排和协作流程是小组工作建议；课程要求以原始指南及教学团队后续通知为准。
