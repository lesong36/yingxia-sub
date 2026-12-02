# yingxia-sub

映匣（Yingxia / tvbox-silicon）用的私人订阅。全部是苹果 CMS 标准接口（`type: 1`），
不依赖 jar / JS 插件，AVPlayer 直连 m3u8 —— 插件源一崩整页空白的问题在这份配置里不存在。

## 导入地址

```
https://lesong36.github.io/yingxia-sub/sub.json
```

映匣：`设置 → Subscriptions → Add`，粘贴上面这条。

## 咪咕直播（本机服务）

咪咕的 HLS 地址带签名 + 时间戳，几小时就过期，任何静态 txt/m3u 都活不过一天。
所以直播走本机服务：`~/.hermes/migu_video`（develop202/migu_video）以 LaunchAgent 常驻，
每次播放时现签地址。

```
http://192.168.0.108:1234/interface.txt      # m3u，453 条频道
http://192.168.0.108:1234/playback.xml       # EPG 节目单
```

Mac 换 IP 后改 `~/Library/LaunchAgents/com.coty.miguvideo.plist` 里的 `mhost` 再
`launchctl unload/load`。体育赛程里的「回放」是 FLV，AVPlayer 播不了，只留 HLS 频道。

## 维护

- `sources.json` —— 想加源/删源改这里，push 后自动重测。
- `scripts/build.py` —— 测 `ac=list` + `ac=detail` + 首集 m3u8，写 `sub.json` / `status.json` / `state.json`。
- 测源在**本机**跑（launchd，每天 08:05 + 开机补跑），跑完自动 commit & push。
  大陆直连被 reset 的域名会自动退回本机代理 127.0.0.1:7897 重试，这类源标 `ok-proxy`
  （Mac 上能用，手机没挂梯子会失败）；`warn` 是这次没测通，`dead` 是连续两次失败。
- GitHub Actions 只做 JSON 结构校验，**不测源**：runner 在美国，16 条只通 4 条，测了会误杀。
- `status.json` 里有每个源的 classes / total / 最新更新时间，想挑着启用就看它。
