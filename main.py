import base64
import csv
import hashlib
import hmac
import json
import os
import re
import time
from datetime import datetime

import requests


BASE_URL = "http://sqk.ziboshuiwen.com"
WATER_LEVEL_URL = f"{BASE_URL}/Shui/ShiShiShuiWei.aspx"
FLOW_RATE_URL = f"{BASE_URL}/Shui/ShiCeLiuLiang.aspx"


def get_station_row(session, url, station_name):
    """Return a station's data row embedded in a hydrology page."""
    response = session.get(url, timeout=30)
    response.raise_for_status()

    decoder = json.JSONDecoder()
    for match in re.finditer(r'"f0"\s*:\s*', response.text):
        row, _ = decoder.raw_decode(response.text, match.end())
        if len(row) > 1 and station_name in row[1]:
            return row

    raise ValueError(f"页面 {url} 中未找到测站“{station_name}”")


def get_data():
    """Fetch current water level and the latest measured flow for 岔河."""
    with requests.Session() as session:
        water_row = get_station_row(session, WATER_LEVEL_URL, "岔河")
        flow_row = get_station_row(session, FLOW_RATE_URL, "岔河")

    water_level = water_row[2]
    flow_rate = flow_row[2]
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    message_content = f"岔河 水位: {water_level}，流量: {flow_rate}"
    print(message_content)
    return message_content, current_time, water_level, flow_rate


def create_sign(secret, timestamp):
    """生成签名"""
    secret_enc = secret.encode('utf-8')
    string_to_sign = '{}\n{}'.format(timestamp, secret)
    string_to_sign_enc = string_to_sign.encode('utf-8')
    hmac_code = hmac.new(secret_enc, string_to_sign_enc, digestmod=hashlib.sha256).digest()
    sign = base64.b64encode(hmac_code).decode('utf-8')
    return sign

def send_dingtalk_message_with_sec(webhook_url, secret, message):
    timestamp = str(round(time.time() * 1000))
    sign = create_sign(secret, timestamp)
    
    headers = {'Content-Type': 'application/json;charset=utf-8'}
    data = {
        "msgtype": "text",
        "text": {
            "content": message
        },
        "timestamp": timestamp,
        "sign": sign
    }
    
    url_with_sec = f"{webhook_url}&timestamp={timestamp}&sign={sign}"
    response = requests.post(url_with_sec, json=data, headers=headers)
    
    if response.status_code == 200:
        print("消息发送成功")
    else:
        print(f"消息发送失败，错误码：{response.status_code}")

def save_to_csv(filename, date_str, water_level, flow_rate):
    """将数据保存到CSV文件"""
    # 检查文件是否存在，用来决定是否需要写入表头
    file_exists = os.path.isfile(filename)
    
    # 使用 utf-8-sig 编码可以防止在 Excel 中打开时中文乱码
    with open(filename, mode='a', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        if not file_exists:
            # 首次创建文件时，写入表头
            writer.writerow(['记录时间', '监测点', '水位', '流量'])
            
        writer.writerow([date_str, '岔河', water_level, flow_rate])
        print(f"数据已成功写入 {filename}")

def main():
    webhook_base_url = os.getenv("webhook_base_url")
    secret = os.getenv("secret")

    # 获取数据，这里解包返回的四个变量
    message_content, current_time, water_level, flow_rate = get_data()
    
    # 如果成功获取到了水位和流量，就写入 CSV
    if water_level is not None and flow_rate is not None:
        csv_filename = "water_data.csv" # 你可以自定义保存的文件名或路径
        save_to_csv(csv_filename, current_time, water_level, flow_rate)

    # 推送钉钉消息
    if webhook_base_url and secret:
        send_dingtalk_message_with_sec(webhook_base_url, secret, message_content)
    else:
        print("未配置 webhook_base_url 或 secret，跳过钉钉推送。")

if __name__ == '__main__':
    main()

