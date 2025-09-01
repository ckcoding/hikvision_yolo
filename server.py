#!/usr/bin/env python3
import os
import logging
from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
from requests.auth import HTTPBasicAuth

app = Flask(__name__)
CORS(app)  # 允许本地网页直接调用

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')

CAM_HOST = os.getenv('CAM_HOST', '192.168.1.64')  # 相机 IP 或主机名
CAM_USER = os.getenv('CAM_USER', 'admin')
CAM_PASS = os.getenv('CAM_PASS', '12345')
CHANNEL = int(os.getenv('CHANNEL', '1'))  # PTZ 通道，通常为 1
TIMEOUT = float(os.getenv('CAM_TIMEOUT', '3'))  # 秒

# ISAPI 连续移动接口（大多数海康固件支持）
# 参考：PUT /ISAPI/PTZCtrl/channels/{CHANNEL}/continuous
# XML 体：<PTZData><pan>int</pan><tilt>int</tilt><zoom>int</zoom></PTZData>
# 取值范围通常 -100 ~ 100，0 表示停止

def _isapi_url(path: str):
    return f"http://{CAM_HOST}{path}"


def _ptz_continuous(pan: int, tilt: int, zoom: int = 0):
    url = _isapi_url(f"/ISAPI/PTZCtrl/channels/{CHANNEL}/continuous")
    xml = f"""<?xml version='1.0' encoding='UTF-8'?>
<PTZData>
  <pan>{int(pan)}</pan>
  <tilt>{int(tilt)}</tilt>
  <zoom>{int(zoom)}</zoom>
</PTZData>"""
    resp = requests.put(
        url,
        data=xml.encode('utf-8'),
        headers={'Content-Type': 'application/xml'},
        auth=HTTPBasicAuth(CAM_USER, CAM_PASS),
        timeout=TIMEOUT,
    )
    return resp


@app.route('/api/ptz', methods=['POST'])
def api_ptz():
    data = request.get_json(silent=True) or {}
    action = str(data.get('action', '')).lower().strip()
    speed = int(data.get('speed', 40))
    stop = bool(data.get('stop', False))

    # 限制速度范围到 10~100，并映射到 -100~100
    speed = max(10, min(100, speed))

    pan = tilt = 0

    if stop:
        pan = tilt = 0
    else:
        if action == 'up':
            tilt = +speed
        elif action == 'down':
            tilt = -speed
        elif action == 'left':
            pan = -speed
        elif action == 'right':
            pan = +speed
        else:
            return jsonify({'ok': False, 'error': 'invalid action'}), 400

    try:
        r = _ptz_continuous(pan, tilt, 0)
        if r.status_code // 100 != 2:
            app.logger.warning('PTZ HTTP %s: %s', r.status_code, r.text[:200])
            return jsonify({'ok': False, 'status': r.status_code, 'body': r.text}), 502
        return jsonify({'ok': True})
    except requests.RequestException as e:
        app.logger.exception('PTZ request error')
        return jsonify({'ok': False, 'error': str(e)}), 502


@app.route('/api/health', methods=['GET'])
def api_health():
    return jsonify({'ok': True, 'cam': CAM_HOST, 'channel': CHANNEL})


if __name__ == '__main__':
    port = int(os.getenv('PORT', '8001'))
    app.run(host='0.0.0.0', port=port)
