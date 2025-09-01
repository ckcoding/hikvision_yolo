# 最小性能海康视频网页播放（HLS）

该页面位于 `web/index.html`，通过 hls.js 播放 HLS 清单 `hls/stream.m3u8`。建议用 FFmpeg 将海康威视 RTSP 流“无转码”重封装为 HLS，以尽量减少 CPU 占用。

- 适用 CPU：如 Intel Celeron 1005M（无 AVX），尽量避免转码。
- 浏览器兼容：请确保摄像头输出 H.264（AVC）。大多数浏览器不支持 H.265（HEVC）HLS。

## 目录结构
```
web/
  index.html        # 播放页
  README.md         # 使用说明
  hls/
    stream.m3u8     # HLS 清单（FFmpeg 生成）
    seg_00001.ts    # 分片（FFmpeg 生成）
```

## 海康 RTSP 地址示例
- 主码流（通常 1080p）：`rtsp://USER:PASS@CAMERA_IP:554/Streaming/Channels/101`
- 子码流（较低码率，推荐在弱机上浏览）：`rtsp://USER:PASS@CAMERA_IP:554/Streaming/Channels/102`

说明：`101`/`102` 中，`1` 代表通道号，`01/02` 代表主/子码流。请在相机“视频/音频编码”里将编码格式设置为 H.264。

## 用 FFmpeg 生成 HLS（无转码）
将 RTSP 重封装为 HLS，尽量降低延迟与 CPU：

```bash
# 在项目根目录执行，输出到 web/hls/
ffmpeg \
  -rtsp_transport tcp -fflags nobuffer -flags low_delay \
  -stimeout 5000000 \
  -i "rtsp://USER:PASS@CAMERA_IP:554/Streaming/Channels/102" \
  -c:v copy -an \
  -f hls \
  -hls_time 1 -hls_list_size 6 \
  -hls_flags delete_segments+append_list+program_date_time \
  -hls_segment_type mpegts \
  -hls_segment_filename web/hls/seg_%05d.ts \
  web/hls/stream.m3u8
```

- `-c:v copy`：不转码，仅重封装（CPU 负载最低）。
- `-an`：去掉音频，进一步省 CPU/带宽（需要音频可去掉该参数）。
- `-hls_time 1`：1 秒分片，缩短直播延迟。
- `delete_segments+append_list`：列表保持较短、自动删旧分片，节省磁盘。
- 如相机只有 H.265，可尝试相机改为 H.264；若必须转码，可将 `-c:v copy` 改为 `-c:v libx264 -preset veryfast -tune zerolatency -crf 23`（弱机上不推荐）。

## 启动一个本地静态服务器
你需要用 HTTP 提供 `web/` 目录才能在浏览器播放。

- Python 简单起服务（本机预览）
```bash
python3 -m http.server 8000 --directory web
# 浏览器访问：http://localhost:8000/
```

- Nginx（生产建议）片段
```
server {
    listen 80;
    server_name _;
    root /path/to/hikvision_yolo/web;

    location /hls/ {
        types {
            application/vnd.apple.mpegurl m3u8;
            video/mp2t ts;
        }
        add_header Cache-Control no-cache;
    }
}
```

## 浏览器打开
将 FFmpeg 跑起来后，打开：
```
http://<你的服务器>:<端口>/
```
若一开始被拦截自动播放，请手动点播放键。

## 常见问题
- 看不到画面/报错 404：确认 `web/hls/stream.m3u8` 是否存在且可访问。
- 只听得到声音/黑屏：多数情况下是相机输出 H.265，需改为 H.264。
- 延迟较高：
  - 将 `-hls_time` 调小（如 1），`-hls_list_size` 小一些（如 4–6）。
  - hls.js 中已开启 `lowLatencyMode`；网络抖动大时可适度放宽 `liveMaxLatencyDuration`。
- CPU 占用高：
  - 确认 `-c:v copy` 生效；优先使用子码流（`102`）。
  - 关闭音频（`-an`）。
```
