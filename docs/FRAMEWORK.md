# 两个仓库的关系 · Framework ↔ Game

本仓库是**完整游戏**；另有一个从本作战斗核心抽离出来的通用开源框架：

- [A Wuxia Dream · Turn-Based Card Battle Framework](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework)
- 框架的 [README](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework#readme)、[内容 schema](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework/blob/main/docs/CONTENT_SCHEMA.md)、[API 参考](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework/blob/main/docs/API_REFERENCE.md)

## 各自负责什么

| 仓库 | 内容 | 适合谁 |
|---|---|---|
| **A-Wuxia-Dream（本仓库）** | 完整游戏：36 张卡牌、3 英雄、6 悬赏、丹药/穴窍/装备/商肆/秘境/事件/周目，全部原创美术与音频，UI 场景，双端发布物 | 想玩游戏、看完整实现、学习一个成品如何组织内容与界面的人 |
| **Card Battle Framework** | 纯逻辑核心：内容校验、9 种效果、10 种条件、6 种状态、敌人意图导演、确定性 RNG、快照恢复、341 条测试；**无本游戏素材或上层系统** | 想直接拿来开发自己回合制卡牌游戏的开发者 |

## 如何互相借鉴

- 想在自己的 Godot 4 项目中复用一个干净的回合制卡牌核心：从框架仓库复制 `addons/card_battle_framework/`，按它的内容 schema 写自己的卡牌与敌人；本仓库展示一个完整游戏如何组织英雄、卡牌、敌人、状态、UI 与内容数据。
- 想在本作基础上改玩法：读 [`scripts/core/battle_model.gd`](../scripts/core/battle_model.gd)、[`scripts/data/expansion_data.gd`](../scripts/data/expansion_data.gd)、[`scripts/data/event_data.gd`](../scripts/data/event_data.gd)，以及 [`docs/`](.) 下的核心/扩展文档。
- 两个仓库均采用 MIT；欢迎提交 issue / PR。框架仓库使用 PR 分支保护与 CI，游戏仓库同样配置了 CI 与安全设置。

> 注：本作的核心规则与框架的设计同源，但游戏仍保留自己专用的英雄被动、丹药、装备、周目与联网逻辑；框架是抽离和泛化后的版本，两者不通过代码依赖或子模块耦合。
