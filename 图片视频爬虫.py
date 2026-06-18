import requests
import re
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import os
import time
import sys
import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Semaphore

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# 常量定义
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
MEDIA_PATTERNS = {
    'images': r'^https?://.*\.(jpg|jpeg|png|gif|bmp|tiff)(\?.*)?$',
    'videos': r'^https?://.*\.(mp4|webm|ogg|mov)(\?.*)?$'
}
# 可根据需要添加更多请求头字段
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": None
}
# 可使用代理列表，这里仅作示例
PROXIES = {
    # 'http': 'http://proxy.example.com:8080',
    # 'https': 'http://proxy.example.com:8080'
}
# 信号量用于限制并发请求数量
SEM = Semaphore(5)

def is_valid_url(url):
    """验证URL是否合法"""
    return bool(re.match(r'^https?://', url))

def download_file(url, save_path):
    """下载文件"""
    with SEM:
        try:
            with requests.get(url, headers=HEADERS, proxies=PROXIES, allow_redirects=True, timeout=10) as response:
                response.raise_for_status()
                with open(save_path, 'wb') as f:
                    f.write(response.content)
                return True
        except requests.exceptions.Timeout:
            logging.error(f"下载超时，URL: {url}")
        except requests.exceptions.ConnectionError:
            logging.error(f"连接错误，URL: {url}")
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 403:
                logging.error(f"请求被拒绝，状态码 403，可能触发反爬虫机制，请检查请求头或更换代理。URL: {url}")
            elif e.response.status_code == 404:
                logging.error(f"资源未找到，状态码 404。URL: {url}")
            else:
                logging.error(f"下载时发生HTTP错误: {e}，URL: {url}")
        except requests.RequestException as e:
            logging.error(f"下载时发生错误: {e}，URL: {url}")
    return False

def clean_filename(filename):
    """清理文件名中的非法字符"""
    return re.sub(r'[\/:*?"<>|]', '', filename)

def fetch_media(tag, media_type, base_url):
    """获取媒体文件"""
    media_url = tag.get('src')
    if media_url:
        media_url = urljoin(base_url, media_url)
        if not re.match(MEDIA_PATTERNS[media_type], media_url):
            return
        media_name = clean_filename(media_url.split('/')[-1])
        save_dir = f'downloaded_{media_type}'
        if not os.path.exists(save_dir):
            os.makedirs(save_dir)
        save_path = os.path.join(save_dir, media_name)
        if os.path.exists(save_path):
            logging.info(f"文件已存在，跳过下载: {save_path}")
            return
        if download_file(media_url, save_path):
            logging.info(f"{media_type.capitalize()} {media_name} 下载成功")
        time.sleep(0.5)

def fetch_webpage(url):
    """抓取网页中的图片和视频"""
    if not is_valid_url(url):
        logging.error("无效的URL，请检查输入。")
        return
    HEADERS['Referer'] = url
    time.sleep(0.5)
    try:
        with requests.get(url, headers=HEADERS, proxies=PROXIES, allow_redirects=True, timeout=10) as response:
            response.raise_for_status()
            try:
                soup = BeautifulSoup(response.text, 'html.parser')
                media_types = {
                    'images': soup.find_all('img'),
                    'videos': soup.find_all('video')
                }
                with ThreadPoolExecutor(max_workers=10) as executor:
                    for media_type, tags in media_types.items():
                        for tag in tags:
                            executor.submit(fetch_media, tag, media_type, url)
            except Exception as e:
                logging.error(f"解析网页时发生错误: {e}")
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 400:
            logging.error(f"请求错误，状态码: {e.response.status_code}，请检查URL是否正确或请求是否符合网站要求。URL: {url}")
        elif e.response.status_code == 403:
            logging.error(f"请求被拒绝，状态码 403，可能触发反爬虫机制，请检查请求头或更换代理。URL: {url}")
        elif e.response.status_code == 404:
            logging.error(f"资源未找到，状态码 404。URL: {url}")
        else:
            logging.error(f"请求网页失败，状态码: {e.response.status_code}")
    except requests.RequestException as e:
        logging.error(f"发生错误: {e}")

if __name__ == "__main__":
    webpage_url = input("请输入网页链接: ")
    fetch_webpage(webpage_url)
