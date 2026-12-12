# 北京大学行为经济学 Track C 小组项目

研究主题为社交媒体评论倾向与点赞数量对消费者购买决策的影响。项目用大语言模型模拟具有不同特征的消费者，考察评论线索对购买意愿和购买选择的影响。模拟结果的解释范围限于所用模型、提示词、场景和材料，向真实消费者外推需要独立的人类数据。

[验收说明](验收说明.md)汇总候选正式排程、两轮预实验结果和离线复核命令。

## 接手顺序

1. 阅读 [项目状态](PROJECT_STATUS.md)、[待办与分工](TASKS.md) 和 [决策记录](DECISIONS.md)。
2. 核对 [课程要求](requirements/track_c.md) 和 [交接原文](requirements/交接说明_原文.txt)。
3. 对照 [材料审核](materials/processed/materials_review.md) 和 [组员成果审核](project_management/member_submissions_review.md)。
4. 以 [文献台账](REFERENCES.md) 核对报告引文。在组内确认研究问题及设计后更新版本，再推进试跑。

| 路径 | 使用方式 |
| --- | --- |
| `requirements/` | 大纲、建模课件、交接原件和要求摘要 |
| `project_management/` | 组员交付审核和问题记录 |
| `references/source/` | 理论整理原稿 |
| `materials/raw/` | 商品选择原稿及按原顺序转录的评论 |
| `materials/processed/` | 商品卡、逐条审核、清洗建议 |
| `experiment/submissions/` | 实验方案原稿和配套排程 |
| `experiment/{personas,prompts,configs,scripts}/` | 待设计确认后的实验输入与代码 |
| `data/{raw,processed}/` | 未来的模型原始输出与派生数据 |
| `analysis/`、`figures/`、`report/` | 统计分析、图表和报告 |

当前方案为 MUKO 保温杯的评论倾向 × 点赞数 2×2 主实验，外加无评论基准组。见 [实验方案 v0.1](experiment/configs/MUKO_实验方案_v0.1.md) 和 [已填正文的排程 v0.2](experiment/configs/MUKO_实验排程_v0.2.csv)。[10 对评论包](materials/processed/MUKO_评论包审核稿_v0.1.md)经组长审核通过，并已按条目顺序写入排程。新增组员文件请保留版本，审核后同步更新状态、待办和决策。CSV 使用 UTF-8 BOM，评论中的原始换行由 CSV 引号保留。

## 正式实验数据

- [建模交接 CSV](data/formal/deepseek_flash_v0.3/MUKO_DeepSeek_正式实验建模数据.csv)包含 750 条逐试次数据和实验变量编码。
- [正式实验验收记录](data/formal/deepseek_flash_v0.3/正式实验验收.md)包含运行统计和原始回复入口。
