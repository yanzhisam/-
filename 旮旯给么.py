import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
import requests
from bs4 import BeautifulSoup
import time
import csv
import json
from urllib.robotparser import RobotFileParser
from urllib.parse import urljoin


class TouchGalCrawler:
    def __init__(self, base_url="https://www.touchgal.io/"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.8,en;q=0.6',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        })

    def check_robots(self):
        """检查robots.txt"""
        rp = RobotFileParser()
        rp.set_url(urljoin(self.base_url, "robots.txt"))
        try:
            rp.read()
            return rp.can_fetch("*", self.base_url)
        except:
            print("无法读取robots.txt，默认允许爬取")
            return True

    def get_page(self, url):
        """获取页面内容"""
        try:
            response = self.session.get(url, timeout=10,verify=False)
            response.raise_for_status()
            response.encoding = response.apparent_encoding
            return response.text
        except requests.RequestException as e:
            print(f"请求失败 {url}: {e}")
            return None

    def parse_game_list(self, html):
        """解析游戏列表页面"""
        if not html:
            return []

        soup = BeautifulSoup(html, 'html.parser')
        games = []

        # 根据实际网站结构调整选择器
        # 这里使用常见的选择器，需要根据实际页面结构调整
        game_cards = soup.select('.game-card, .post, article, .item')

        for card in game_cards:
            game = {}

            # 提取标题
            title_elem = card.select_one('h2, h3, .title, .post-title')
            if title_elem:
                game['title'] = title_elem.get_text(strip=True)

            # 提取链接
            link_elem = card.select_one('a')
            if link_elem and link_elem.get('href'):
                game['link'] = urljoin(self.base_url, link_elem['href'])

            # 提取图片
            img_elem = card.select_one('img')
            if img_elem and img_elem.get('src'):
                game['image'] = urljoin(self.base_url, img_elem['src'])

            # 提取描述
            desc_elem = card.select_one('.description, .excerpt, p')
            if desc_elem:
                game['description'] = desc_elem.get_text(strip=True)[:200]

            if game.get('title') or game.get('link'):
                games.append(game)

        return games

    def parse_game_detail(self, html):
        """解析游戏详情页面"""
        if not html:
            return {}

        soup = BeautifulSoup(html, 'html.parser')
        details = {}

        # 标题
        title_elem = soup.select_one('h1, .entry-title, .post-title')
        if title_elem:
            details['title'] = title_elem.get_text(strip=True)

        # 下载链接
        download_links = []
        for link in soup.select('a[href*="download"], a[href*="pan"], a[href*="drive"]'):
            href = link.get('href')
            text = link.get_text(strip=True)
            if href:
                download_links.append({
                    'text': text,
                    'url': urljoin(self.base_url, href)
                })
        details['download_links'] = download_links

        # 图片
        images = []
        for img in soup.select('img'):
            src = img.get('src') or img.get('data-src')
            if src:
                images.append(urljoin(self.base_url, src))
        details['images'] = images

        # 提取所有文本内容
        content_elem = soup.select_one('.entry-content, .post-content, article')
        if content_elem:
            details['content'] = content_elem.get_text(strip=True)[:500]

        return details

    def save_to_csv(self, data, filename="games.csv"):
        """保存到CSV文件"""
        if not data:
            return

        keys = set()
        for item in data:
            keys.update(item.keys())

        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=list(keys))
            writer.writeheader()
            writer.writerows(data)

        print(f"数据已保存到 {filename}")

    def save_to_json(self, data, filename="games.json"):
        """保存到JSON文件"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"数据已保存到 {filename}")

    def crawl(self, max_pages=3, save_format='csv'):
        """主爬取函数"""
        if not self.check_robots():
            print("robots.txt 不允许爬取，程序退出")
            return

        all_games = []

        # 爬取列表页面
        for page in range(1, max_pages + 1):
            if page == 1:
                url = self.base_url
            else:
                # 根据实际分页结构调整
                url = urljoin(self.base_url, f"page/{page}/")

            print(f"正在爬取第 {page} 页: {url}")
            html = self.get_page(url)

            if html:
                games= self.parse_game_list(html)
                print(f"第 {page} 页找到 {len(games)} 个游戏")
                all_games.extend(games)
                # 添加延时，避免请求过快
                time.sleep(2)

        # 保存结果
        if all_games:
            if save_format == 'csv':
                self.save_to_csv(all_games)
            elif save_format == 'json':
                self.save_to_json(all_games)
            else:
                self.save_to_json(all_games)

        print(f"总共找到 {len(all_games)} 个游戏")
        return all_games

    def crawl_details(self, games, save_format='json'):
        """爬取游戏详情"""
        detailed_games = []

        for i, game in enumerate(games[:10]):  # 只爬取前10个，避免过多请求
            if 'link' not in game:
                continue

            print(f"正在爬取详情 {i + 1}/10: {game.get('title', 'Unknown')}")
            html = self.get_page(game['link'])

            if html:
                details = self.parse_game_detail(html)
                game.update(details)
                detailed_games.append(game)

                time.sleep(2)  # 延时

        # 保存详情
        if save_format == 'json':
            self.save_to_json(detailed_games, "game_details.json")
        else:
            self.save_to_csv(detailed_games, "game_details.csv")

        return detailed_games


# 使用示例
if __name__ == "__main__":
    crawler = TouchGalCrawler()

    # 爬取游戏列表
    games = crawler.crawl(max_pages=3, save_format='json')

    # 如果需要爬取详情，取消注释下面这行
    # details = crawler.crawl_details(games, save_format='json')
