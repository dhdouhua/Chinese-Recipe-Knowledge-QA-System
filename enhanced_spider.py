import requests
from bs4 import BeautifulSoup
import json
import time
import re
import os
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict, field
from pathlib import Path
import random
import hashlib
from urllib.parse import urljoin, urlparse


@dataclass
class EnhancedRecipe:
    recipe_id: str
    name: str
    cuisine_type: str
    main_ingredients: List[str]
    auxiliary_ingredients: List[str]
    seasonings: List[str]
    steps: List[Dict]
    description: str
    image_url: str
    local_image_path: str
    source_url: str
    tags: List[str]
    difficulty: str
    cooking_time: str
    servings: str
    flavor: str
    nutrition: Dict
    efficacy: List[str]
    suitable_people: List[str]
    taboos: List[str]
    tips: List[str]
    calories: str
    protein: str
    fat: str
    carbs: str


class EnhancedMeishijieSpider:
    def __init__(self, output_dir: str = "crawled_data", image_dir: str = "images"):
        self.base_url = "https://www.meishijie.cc"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.image_dir = Path(image_dir)
        self.image_dir.mkdir(exist_ok=True)
        self.recipes: List[EnhancedRecipe] = []
        self.failed_ids: List[str] = []
        self.existing_ids: set = set()
        
        self.cuisine_mapping = {
            "川菜": "chuancai",
            "鲁菜": "lucai",
            "粤菜": "yuecai",
            "苏菜": "sucai",
            "浙菜": "zhecai",
            "闽菜": "mincai",
            "湘菜": "xiangcai",
            "徽菜": "huicai",
            "家常菜": "jiachangcai",
            "素食": "sushi",
            "凉菜": "liangcai",
            "汤": "tang",
            "甜品": "tianpin",
            "面食": "mianshi",
            "烘焙": "hongbei",
        }
        
        self.efficacy_keywords = {
            "补血": ["补血", "养血", "益气补血", "气血双补"],
            "补气": ["补气", "益气", "健脾益气"],
            "滋阴": ["滋阴", "养阴", "润燥", "润肺"],
            "壮阳": ["壮阳", "补肾", "温肾"],
            "养胃": ["养胃", "健脾", "和胃", "暖胃"],
            "清热": ["清热", "解毒", "降火", "清火"],
            "消食": ["消食", "开胃", "助消化"],
            "美容": ["美容", "养颜", "润肤", "美白"],
            "减肥": ["减肥", "瘦身", "低脂", "低热量"],
            "增强免疫力": ["增强免疫力", "提高免疫", "抗病"],
            "安神": ["安神", "助眠", "宁心"],
            "润肺": ["润肺", "止咳", "化痰"],
        }
        
        self.nutrition_keywords = {
            "蛋白质": ["蛋白质", "高蛋白"],
            "维生素": ["维生素", "维C", "维A", "维E", "维B"],
            "钙": ["钙", "补钙", "高钙"],
            "铁": ["铁", "补血", "补铁"],
            "锌": ["锌", "补锌"],
            "膳食纤维": ["膳食纤维", "纤维素"],
        }
    
    def get_page(self, url: str, retry: int = 3) -> Optional[BeautifulSoup]:
        for i in range(retry):
            try:
                response = self.session.get(url, timeout=15)
                response.encoding = 'utf-8'
                if response.status_code == 200:
                    return BeautifulSoup(response.text, 'html.parser')
                elif response.status_code == 404:
                    return None
            except Exception as e:
                print(f"请求失败 ({i+1}/{retry}): {url}, 错误: {e}")
                time.sleep(2)
        return None
    
    def download_image(self, image_url: str, recipe_id: str) -> str:
        if not image_url or image_url.startswith('data:'):
            return ""
        
        try:
            ext = '.jpg'
            if '.png' in image_url.lower():
                ext = '.png'
            elif '.gif' in image_url.lower():
                ext = '.gif'
            elif '.webp' in image_url.lower():
                ext = '.webp'
            
            filename = f"{recipe_id}{ext}"
            filepath = self.image_dir / filename
            
            if filepath.exists():
                return str(filepath)
            
            response = self.session.get(image_url, timeout=15, stream=True)
            if response.status_code == 200:
                with open(filepath, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                print(f"  下载图片: {filename}")
                return str(filepath)
        except Exception as e:
            print(f"  图片下载失败: {e}")
        
        return ""
    
    def parse_recipe_page(self, soup: BeautifulSoup, recipe_id: str) -> Optional[EnhancedRecipe]:
        try:
            name_tag = soup.find('h1') or soup.find('title')
            name = name_tag.get_text(strip=True) if name_tag else ""
            name = name.replace("的做法", "").replace(" - 美食杰", "").strip()
            
            if not name:
                return None
            
            text_content = soup.get_text()
            
            description = ""
            paragraphs = soup.find_all('p')
            for p in paragraphs[:10]:
                text = p.get_text(strip=True)
                if len(text) > 30 and '步骤' not in text and '主料' not in text and '辅料' not in text:
                    if '功效' not in text and '营养' not in text[:10]:
                        description = text
                        break
            
            main_ingredients = []
            auxiliary_ingredients = []
            seasonings = []
            
            main_section = soup.find('div', class_='recipe_ingredients') or soup.find('div', class_='ingredients')
            if main_section:
                items = main_section.find_all('li') or main_section.find_all('span')
                for item in items:
                    ing_name = item.get_text(strip=True)
                    ing_name = re.sub(r'\d+[克g毫升ml斤两勺]', '', ing_name).strip()
                    ing_name = re.sub(r'适量|少许', '', ing_name).strip()
                    if ing_name and len(ing_name) > 1:
                        main_ingredients.append(ing_name)
            
            if not main_ingredients:
                main_pattern = r'主料[：:]\s*([^\n]+)'
                match = re.search(main_pattern, text_content)
                if match:
                    main_text = match.group(1)
                    items = re.split(r'[、,，]+', main_text)
                    for item in items:
                        item = re.sub(r'\d+[克g毫升ml斤两]', '', item).strip()
                        item = re.sub(r'适量|少许', '', item).strip()
                        if item and len(item) > 1 and item not in ['主料', '辅料']:
                            main_ingredients.append(item)
            
            aux_pattern = r'辅料[：:]\s*([^\n]+)'
            match = re.search(aux_pattern, text_content)
            if match:
                aux_text = match.group(1)
                items = re.split(r'[、,，]+', aux_text)
                for item in items:
                    item = re.sub(r'\d+[克g毫升ml斤两]', '', item).strip()
                    item = re.sub(r'适量|少许', '', item).strip()
                    if item and len(item) > 1 and item not in ['主料', '辅料']:
                        seasoning_keywords = ['盐', '酱油', '醋', '糖', '料酒', '胡椒', '孜然', 
                                             '辣椒', '花椒', '八角', '桂皮', '香叶', '蚝油', 
                                             '生抽', '老抽', '鸡精', '味精', '淀粉', '蒜', '姜', '葱']
                        if any(kw in item for kw in seasoning_keywords):
                            seasonings.append(item)
                        else:
                            auxiliary_ingredients.append(item)
            
            steps = []
            step_divs = soup.find_all('div', class_='step') or soup.find_all('li', class_='step')
            for idx, step_div in enumerate(step_divs):
                step_text = step_div.get_text(strip=True)
                step_img = ""
                img_tag = step_div.find('img')
                if img_tag:
                    step_img = img_tag.get('src', '') or img_tag.get('data-src', '')
                
                step_num_match = re.match(r'^(\d+)', step_text)
                if step_num_match:
                    step_num = int(step_num_match.group(1))
                    step_text = re.sub(r'^\d+[、.．:：\s]*', '', step_text)
                else:
                    step_num = idx + 1
                
                if step_text and len(step_text) > 5:
                    steps.append({
                        'step': step_num,
                        'content': step_text,
                        'image': step_img
                    })
            
            if not steps:
                step_pattern = r'(\d+)[、.．:：]\s*([^\n]+)'
                matches = re.findall(step_pattern, text_content)
                seen_steps = set()
                for step_num, content in matches:
                    content = content.strip()
                    if content and len(content) > 5 and content not in seen_steps:
                        if '主料' not in content and '辅料' not in content and '功效' not in content:
                            steps.append({
                                'step': int(step_num),
                                'content': content,
                                'image': ''
                            })
                            seen_steps.add(content)
            
            image_url = ""
            main_img = soup.find('img', class_='recipe_img') or soup.find('img', class_='dish-img')
            if main_img:
                image_url = main_img.get('src', '') or main_img.get('data-src', '')
            
            if not image_url:
                all_imgs = soup.find_all('img')
                for img in all_imgs:
                    src = img.get('src', '') or img.get('data-src', '') or ''
                    if src and not src.startswith('data:'):
                        if any(kw in src.lower() for kw in ['recipe', 'caipu', 'dish', 'food', 'upload', 'img']):
                            image_url = src
                            break
            
            local_image_path = ""
            if image_url:
                if not image_url.startswith('http'):
                    image_url = urljoin(self.base_url, image_url)
                local_image_path = self.download_image(image_url, recipe_id)
            
            cuisine_type = "家常菜"
            cuisine_keywords = {
                "川菜": ["麻辣", "水煮", "回锅", "鱼香", "宫保", "辣子", "毛血旺", "夫妻肺片", "口水鸡"],
                "粤菜": ["白切", "烧鹅", "叉烧", "煲仔", "清蒸", "豉油"],
                "湘菜": ["剁椒", "小炒肉", "口味虾", "腊肉"],
                "鲁菜": ["糖醋鲤鱼", "九转大肠", "葱烧", "德州扒鸡"],
                "苏菜": ["松鼠桂鱼", "盐水鸭", "狮子头", "大煮干丝"],
                "浙菜": ["东坡肉", "西湖醋鱼", "龙井虾仁", "叫花鸡"],
                "闽菜": ["佛跳墙", "沙茶", "海蛎煎", "荔枝肉"],
                "徽菜": ["臭鳜鱼", "毛豆腐", "徽州一品锅"],
            }
            
            for cuisine, keywords in cuisine_keywords.items():
                if any(kw in name or kw in description for kw in keywords):
                    cuisine_type = cuisine
                    break
            
            tags = []
            tag_section = soup.find('div', class_='tags') or soup.find('div', class_='tag-list')
            if tag_section:
                tag_items = tag_section.find_all('a')
                tags = [t.get_text(strip=True) for t in tag_items if t.get_text(strip=True)]
            
            difficulty = "普通"
            cooking_time = ""
            servings = ""
            
            diff_match = re.search(r'难度[：:]\s*(\S+)', text_content)
            if diff_match:
                difficulty = diff_match.group(1)
            time_match = re.search(r'(?:烹饪|制作|耗时)?时间[：:]\s*(\S+)', text_content)
            if time_match:
                cooking_time = time_match.group(1)
            serv_match = re.search(r'(?:份量|人数|份)[：:]\s*(\S+)', text_content)
            if serv_match:
                servings = serv_match.group(1)
            
            flavor = ""
            flavor_patterns = [
                (r'口味[：:]\s*(\S+)', 1),
                (r'味道[：:]\s*(\S+)', 1),
            ]
            flavor_keywords = ["麻辣", "香辣", "酸甜", "咸鲜", "清淡", "酸甜", "酸辣", "微辣", "中辣", "特辣"]
            for pattern, group in flavor_patterns:
                match = re.search(pattern, text_content)
                if match:
                    flavor = match.group(group)
                    break
            if not flavor:
                for kw in flavor_keywords:
                    if kw in text_content[:500]:
                        flavor = kw
                        break
            
            nutrition = {}
            nutrition_patterns = {
                'calories': r'(?:热量|卡路里)[：:]\s*(\d+)\s*(?:千卡|kcal|卡)?',
                'protein': r'蛋白质[：:]\s*(\d+\.?\d*)\s*g?',
                'fat': r'脂肪[：:]\s*(\d+\.?\d*)\s*g?',
                'carbs': r'碳水[：:]\s*(\d+\.?\d*)\s*g?',
                'fiber': r'纤维[：:]\s*(\d+\.?\d*)\s*g?',
            }
            for key, pattern in nutrition_patterns.items():
                match = re.search(pattern, text_content)
                if match:
                    nutrition[key] = match.group(1)
            
            efficacy = []
            efficacy_section = soup.find('div', class_='efficacy') or soup.find('div', class_='gongxiao')
            if efficacy_section:
                efficacy_text = efficacy_section.get_text()
                for eff_name, keywords in self.efficacy_keywords.items():
                    if any(kw in efficacy_text for kw in keywords):
                        efficacy.append(eff_name)
            
            if not efficacy:
                for eff_name, keywords in self.efficacy_keywords.items():
                    if any(kw in description or kw in text_content[:1000] for kw in keywords):
                        efficacy.append(eff_name)
            
            suitable_people = []
            suitable_patterns = [
                r'适宜人群[：:]\s*([^\n]+)',
                r'适合[：:]\s*([^\n]+)',
                r'适宜[：:]\s*([^\n]+)',
            ]
            for pattern in suitable_patterns:
                match = re.search(pattern, text_content)
                if match:
                    people_text = match.group(1)
                    suitable_people = [p.strip() for p in re.split(r'[、,，]+', people_text) if p.strip()]
                    break
            
            suitable_keywords = ["孕妇", "老人", "儿童", "产妇", "体虚", "贫血", "高血压", "糖尿病"]
            for kw in suitable_keywords:
                if f"适合{kw}" in text_content or f"适宜{kw}" in text_content:
                    if kw not in suitable_people:
                        suitable_people.append(kw)
            
            taboos = []
            taboo_patterns = [
                r'禁忌[：:]\s*([^\n]+)',
                r'不宜[：:]\s*([^\n]+)',
                r'注意事项[：:]\s*([^\n]+)',
            ]
            for pattern in taboo_patterns:
                match = re.search(pattern, text_content)
                if match:
                    taboo_text = match.group(1)
                    taboos = [t.strip() for t in re.split(r'[、,，]+', taboo_text) if t.strip()]
                    break
            
            tips = []
            tips_section = soup.find('div', class_='tips') or soup.find('div', class_='xiaotieshi')
            if tips_section:
                tips_text = tips_section.get_text(strip=True)
                if tips_text:
                    tips.append(tips_text)
            
            tips_patterns = [
                r'小贴士[：:]\s*([^\n]+)',
                r'烹饪技巧[：:]\s*([^\n]+)',
                r'制作要点[：:]\s*([^\n]+)',
            ]
            for pattern in tips_patterns:
                matches = re.findall(pattern, text_content)
                for match in matches:
                    if match and len(match) > 5:
                        tips.append(match.strip())
            
            calories = nutrition.get('calories', '')
            protein = nutrition.get('protein', '')
            fat = nutrition.get('fat', '')
            carbs = nutrition.get('carbs', '')
            
            main_ingredients = [i for i in list(dict.fromkeys(main_ingredients)) if i and len(i) > 1 and i not in ['主料', '辅料', '适量']]
            auxiliary_ingredients = [i for i in list(dict.fromkeys(auxiliary_ingredients)) if i and len(i) > 1]
            seasonings = [i for i in list(dict.fromkeys(seasonings)) if i and len(i) > 1]
            
            return EnhancedRecipe(
                recipe_id=recipe_id,
                name=name,
                cuisine_type=cuisine_type,
                main_ingredients=main_ingredients,
                auxiliary_ingredients=auxiliary_ingredients,
                seasonings=seasonings,
                steps=steps,
                description=description,
                image_url=image_url,
                local_image_path=local_image_path,
                source_url=f"{self.base_url}/caipu/{recipe_id}.html",
                tags=tags,
                difficulty=difficulty,
                cooking_time=cooking_time,
                servings=servings,
                flavor=flavor,
                nutrition=nutrition,
                efficacy=efficacy,
                suitable_people=suitable_people,
                taboos=taboos,
                tips=tips,
                calories=calories,
                protein=protein,
                fat=fat,
                carbs=carbs
            )
        except Exception as e:
            print(f"解析失败: {recipe_id}, 错误: {e}")
            return None
    
    def crawl_recipe(self, recipe_id: str) -> Optional[EnhancedRecipe]:
        if recipe_id in self.existing_ids:
            return None
        
        url = f"{self.base_url}/caipu/{recipe_id}.html"
        print(f"爬取: {url}")
        
        soup = self.get_page(url)
        if soup is None:
            self.failed_ids.append(recipe_id)
            return None
        
        recipe = self.parse_recipe_page(soup, recipe_id)
        if recipe:
            self.recipes.append(recipe)
            self.existing_ids.add(recipe_id)
            print(f"成功: {recipe.name}")
        else:
            self.failed_ids.append(recipe_id)
        
        time.sleep(random.uniform(0.5, 1.5))
        return recipe
    
    def crawl_by_search(self, keywords: List[str], max_per_keyword: int = 10):
        for keyword in keywords:
            print(f"\n搜索关键词: {keyword}")
            search_url = f"{self.base_url}/search/?q={keyword}"
            soup = self.get_page(search_url)
            
            if soup:
                links = soup.find_all('a', href=True)
                recipe_ids = set()
                for link in links:
                    href = link.get('href', '')
                    match = re.search(r'/caipu/(\d+)\.html', href)
                    if match:
                        recipe_ids.add(match.group(1))
                
                print(f"找到 {len(recipe_ids)} 个菜谱")
                
                count = 0
                for rid in list(recipe_ids)[:max_per_keyword]:
                    if rid not in self.existing_ids:
                        self.crawl_recipe(rid)
                        count += 1
                        if count >= max_per_keyword:
                            break
    
    def crawl_by_range(self, start_id: int, end_id: int):
        print(f"\n爬取ID范围: {start_id} - {end_id}")
        total = end_id - start_id + 1
        
        for idx, rid in enumerate(range(start_id, end_id + 1)):
            rid_str = str(rid)
            print(f"\n进度: {idx+1}/{total}")
            self.crawl_recipe(rid_str)
            
            if (idx + 1) % 50 == 0:
                self.save_progress()
    
    def crawl_popular_dishes(self):
        popular_dishes = [
            "红烧肉", "宫保鸡丁", "水煮鱼", "麻婆豆腐", "回锅肉",
            "糖醋排骨", "鱼香肉丝", "剁椒鱼头", "东坡肉", "佛跳墙",
            "口水鸡", "辣子鸡", "毛血旺", "蚂蚁上树", "夫妻肺片",
            "担担面", "酸菜鱼", "水煮肉片", "干煸四季豆", "蒜泥白肉",
            "白切鸡", "烧鹅", "烤乳猪", "蜜汁叉烧", "清蒸鲈鱼",
            "油焖大虾", "清炒虾仁", "西湖醋鱼", "龙井虾仁", "叫花鸡",
            "红烧茄子", "干煸豆角", "酸辣土豆丝", "番茄炒蛋", "蛋炒饭",
            "青椒肉丝", "土豆烧牛肉", "红烧牛肉", "葱爆羊肉", "孜然羊肉",
            "可乐鸡翅", "红烧鸡翅", "啤酒鸭", "老鸭汤", "清蒸鱼",
            "红烧鱼", "糖醋鱼", "干锅花菜", "干锅土豆片", "家常豆腐",
            "红烧豆腐", "酿豆腐", "炒青菜", "蒜蓉生菜", "蚝油生菜",
            "清炒西兰花", "凉拌黄瓜", "凉拌木耳", "凉拌海带丝", "皮蛋豆腐",
            "拍黄瓜", "凉拌三丝", "蛋花汤", "紫菜蛋花汤", "番茄蛋汤",
            "酸辣汤", "冬瓜排骨汤", "玉米排骨汤", "萝卜排骨汤", "莲藕排骨汤",
            "山药排骨汤", "海带排骨汤", "小鸡炖蘑菇", "猪肉炖粉条", "地三鲜",
            "锅包肉", "松鼠桂鱼", "狮子头", "盐水鸭", "大煮干丝",
            "无锡排骨", "樱桃肉", "蟹粉狮子头", "臭鳜鱼", "毛豆腐",
            "徽州一品锅", "黄山炖鸽", "沙茶面", "土笋冻", "海蛎煎",
            "荔枝肉", "醉排骨", "八宝红鲟饭", "鸡汤氽海蚌", "太极明虾",
            "银耳莲子汤", "红枣桂圆汤", "枸杞炖鸡汤", "当归羊肉汤", "黄芪炖鸡",
            "人参鸡汤", "虫草花炖鸡", "百合银耳汤", "莲子猪肚汤", "茯苓糕",
            "山药排骨粥", "红豆薏米粥", "绿豆汤", "银耳雪梨汤", "冰糖雪梨",
            "木瓜炖雪蛤", "燕窝", "花胶炖鸡", "海参小米粥", "鲍鱼捞饭",
        ]
        
        self.crawl_by_search(popular_dishes, max_per_keyword=5)
    
    def crawl_by_cuisine(self, cuisine_types: List[str] = None):
        if cuisine_types is None:
            cuisine_types = list(self.cuisine_mapping.keys())
        
        cuisine_dishes = {
            "川菜": ["麻婆豆腐", "宫保鸡丁", "水煮鱼", "回锅肉", "鱼香肉丝", 
                   "辣子鸡", "口水鸡", "毛血旺", "蚂蚁上树", "夫妻肺片",
                   "水煮肉片", "干煸四季豆", "蒜泥白肉", "担担面", "酸菜鱼"],
            "粤菜": ["白切鸡", "烧鹅", "烤乳猪", "蜜汁叉烧", "清蒸鲈鱼",
                   "油焖大虾", "煲仔饭", "虾饺", "肠粉", "叉烧包"],
            "湘菜": ["剁椒鱼头", "小炒肉", "毛氏红烧肉", "口味虾", "农家小炒肉",
                   "东安子鸡", "永州血鸭", "湘西腊肉", "酸豆角炒肉末"],
            "鲁菜": ["糖醋鲤鱼", "九转大肠", "葱烧海参", "油焖大虾", "德州扒鸡",
                   "四喜丸子", "红烧狮子头", "爆炒腰花", "锅塌豆腐"],
            "苏菜": ["松鼠桂鱼", "叫花鸡", "盐水鸭", "清炖蟹粉狮子头", "大煮干丝",
                   "无锡排骨", "樱桃肉", "松子肉", "蟹粉狮子头", "霸王别姬"],
            "浙菜": ["东坡肉", "西湖醋鱼", "龙井虾仁", "叫化童鸡", "宋嫂鱼羹",
                   "干炸响铃", "荷叶粉蒸肉", "三丝敲鱼", "杭州煨鸡", "冰糖甲鱼"],
            "闽菜": ["佛跳墙", "沙茶面", "土笋冻", "海蛎煎", "荔枝肉",
                   "醉排骨", "八宝红鲟饭", "鸡汤氽海蚌", "太极明虾", "爆炒双脆"],
            "徽菜": ["臭鳜鱼", "毛豆腐", "徽州一品锅", "黄山炖鸽", "问政山笋",
                   "徽州蒸鸡", "胡适一品锅", "中和汤", "方腊鱼", "双爆串"],
        }
        
        for cuisine in cuisine_types:
            if cuisine in cuisine_dishes:
                print(f"\n爬取{cuisine}菜系...")
                self.crawl_by_search(cuisine_dishes[cuisine], max_per_keyword=10)
    
    def crawl_health_dishes(self):
        health_dishes = [
            "银耳莲子汤", "红枣桂圆汤", "枸杞炖鸡汤", "当归羊肉汤", "黄芪炖鸡",
            "人参鸡汤", "虫草花炖鸡", "百合银耳汤", "莲子猪肚汤", "茯苓糕",
            "山药排骨粥", "红豆薏米粥", "绿豆汤", "银耳雪梨汤", "冰糖雪梨",
            "木瓜炖雪蛤", "花胶炖鸡", "海参小米粥", "鲍鱼捞饭", "燕窝",
            "红枣银耳汤", "桂圆红枣茶", "枸杞菊花茶", "玫瑰花茶", "蜂蜜柚子茶",
            "核桃仁粥", "芝麻糊", "花生红枣汤", "黑豆排骨汤", "乌鸡汤",
            "鸽子汤", "羊肉汤", "牛肉汤", "猪心汤", "猪肝汤",
            "鲫鱼豆腐汤", "鲤鱼汤", "鲈鱼汤", "黄鱼汤", "甲鱼汤",
        ]
        
        print("\n爬取养生菜品...")
        self.crawl_by_search(health_dishes, max_per_keyword=8)
    
    def save_progress(self):
        temp_file = self.output_dir / "enhanced_recipes_temp.json"
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump([asdict(r) for r in self.recipes], f, ensure_ascii=False, indent=2)
        print(f"已保存 {len(self.recipes)} 条菜谱到临时文件")
    
    def save_final(self):
        output_file = self.output_dir / "enhanced_recipes.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump([asdict(r) for r in self.recipes], f, ensure_ascii=False, indent=2)
        print(f"\n爬取完成!")
        print(f"成功: {len(self.recipes)} 条")
        print(f"失败: {len(self.failed_ids)} 条")
        print(f"保存到: {output_file}")
        
        if self.failed_ids:
            failed_file = self.output_dir / "failed_ids.json"
            with open(failed_file, 'w', encoding='utf-8') as f:
                json.dump(self.failed_ids, f, ensure_ascii=False, indent=2)
    
    def load_existing(self) -> List[EnhancedRecipe]:
        existing_file = self.output_dir / "enhanced_recipes.json"
        if existing_file.exists():
            with open(existing_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.recipes = [EnhancedRecipe(**r) for r in data]
                self.existing_ids = {r.recipe_id for r in self.recipes}
                print(f"已加载 {len(self.recipes)} 条现有数据")
        return self.recipes


def run_enhanced_spider(mode: str = "popular", start_id: int = None, end_id: int = None):
    spider = EnhancedMeishijieSpider(output_dir="crawled_data", image_dir="images")
    
    spider.load_existing()
    
    if mode == "range" and start_id and end_id:
        ids_to_crawl = [str(i) for i in range(start_id, end_id + 1) if str(i) not in spider.existing_ids]
        for rid in ids_to_crawl:
            spider.crawl_recipe(rid)
    
    elif mode == "popular":
        spider.crawl_popular_dishes()
    
    elif mode == "cuisine":
        spider.crawl_by_cuisine()
    
    elif mode == "health":
        spider.crawl_health_dishes()
    
    elif mode == "search":
        keywords = input("请输入搜索关键词(用逗号分隔): ").split(',')
        keywords = [k.strip() for k in keywords if k.strip()]
        spider.crawl_by_search(keywords)
    
    spider.save_final()
    return spider.recipes


if __name__ == "__main__":
    print("=" * 50)
    print("美食杰增强版菜谱爬虫")
    print("=" * 50)
    print("\n爬取模式:")
    print("1. popular - 热门菜品")
    print("2. cuisine - 按菜系爬取")
    print("3. health - 养生菜品")
    print("4. range - 按ID范围爬取")
    print("5. search - 按关键词搜索")
    
    mode = input("\n请选择模式 (默认: popular): ").strip() or "popular"
    
    start_id = None
    end_id = None
    if mode == "range":
        start_id = int(input("起始ID: "))
        end_id = int(input("结束ID: "))
    
    run_enhanced_spider(mode, start_id, end_id)
