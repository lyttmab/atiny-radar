# ATINY Radar · ATEEZ 活动雷达

非官方粉丝日历。中文响应式网页，月历、成员/类型筛选、收藏、ICS 下载、韩国/美西时间切换。

## 启用网页
1. Settings → Pages → Build and deployment → Source: GitHub Actions.
2. Actions → Refresh ATINY Radar → Run workflow → main → Run workflow.
3. 两个 jobs 均成功后查看 Pages 地址。

## 更新
每天美西 08:00 和 20:00，GitHub 调度可能延迟；长期无仓库活动可能暂停 schedule。网页刷新仅重新读取快照，不会触发后台扫描。
- update.py 扫描 Biaslog、FanCutCut、日本官网 LIVE 及可选 X 官方 API，解析失败保留旧数据。自动候选不等于官方确认；不猜测活动日期。初始记录来自此前提供的资料，需以原始公告复核。
- sources.json 中其余官方、票务和唱片店入口尚未实现自动扫描。
- X API: Settings → Secrets and variables → Actions → New repository secret → X_BEARER_TOKEN. 需要可用的 X 开发者权限，可能收费；不要把 token 写入公开代码。
- 修改 seed.json 维护已核实的活动，再手动运行 workflow。自动扫描尚未经远程运行验证。
- 收藏保存在本机浏览器，网站与活动数据公开。当前不含主动推送提醒。
