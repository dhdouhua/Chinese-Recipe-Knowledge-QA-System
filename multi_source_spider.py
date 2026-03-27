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
from urllib.parse import urljoin, urlparse, quote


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
    source: str


class MultiSourceSpider:
    def __init__(self, output_dir: str = "crawled_data", image_dir: str = "images"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.image_dir = Path(image_dir)
        self.image_dir.mkdir(exist_ok=True)
        self.recipes: List[EnhancedRecipe] = []
        self.failed_urls: List[str] = []
        self.existing_ids: set = set()
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })
        
        self.efficacy_keywords = {
            "补血": ["补血", "养血", "益气补血", "气血双补", "贫血"],
            "补气": ["补气", "益气", "健脾益气", "气虚"],
            "滋阴": ["滋阴", "养阴", "润燥", "润肺", "阴虚"],
            "壮阳": ["壮阳", "补肾", "温肾", "阳虚"],
            "养胃": ["养胃", "健脾", "和胃", "暖胃", "胃寒"],
            "清热": ["清热", "解毒", "降火", "清火", "上火"],
            "消食": ["消食", "开胃", "助消化", "食欲不振"],
            "美容": ["美容", "养颜", "润肤", "美白", "抗衰老"],
            "减肥": ["减肥", "瘦身", "低脂", "低热量", "减脂"],
            "增强免疫力": ["增强免疫力", "提高免疫", "抗病", "免疫"],
            "安神": ["安神", "助眠", "宁心", "失眠"],
            "润肺": ["润肺", "止咳", "化痰", "咳嗽"],
        }
        
        self.cuisine_keywords = {
            "川菜": ["麻辣", "水煮", "回锅", "鱼香", "宫保", "辣子", "毛血旺", "夫妻肺片", "口水鸡", "蚂蚁上树", "担担面", "酸菜鱼", "麻婆"],
            "粤菜": ["白切", "烧鹅", "叉烧", "煲仔", "清蒸", "豉油", "虾饺", "肠粉", "广式"],
            "湘菜": ["剁椒", "小炒肉", "口味虾", "腊肉", "永州血鸭", "湘式"],
            "鲁菜": ["糖醋鲤鱼", "九转大肠", "葱烧", "德州扒鸡", "锅塌", "鲁式"],
            "苏菜": ["松鼠桂鱼", "盐水鸭", "狮子头", "大煮干丝", "无锡排骨", "苏式"],
            "浙菜": ["东坡肉", "西湖醋鱼", "龙井虾仁", "叫花鸡", "宋嫂鱼羹", "浙式"],
            "闽菜": ["佛跳墙", "沙茶", "海蛎煎", "荔枝肉", "土笋冻", "闽式"],
            "徽菜": ["臭鳜鱼", "毛豆腐", "徽州一品锅", "黄山炖鸽", "徽式"],
        }
    
    def get_page(self, url: str, retry: int = 3) -> Optional[BeautifulSoup]:
        for i in range(retry):
            try:
                response = self.session.get(url, timeout=15)
                response.encoding = response.apparent_encoding or 'utf-8'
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
    
    def crawl_xiachufang(self, keywords: List[str], max_per_keyword: int = 5):
        print("\n爬取下厨房数据...")
        base_url = "https://www.xiachufang.com"
        
        for keyword in keywords:
            print(f"\n搜索: {keyword}")
            search_url = f"{base_url}/search/?keyword={quote(keyword)}"
            soup = self.get_page(search_url)
            
            if not soup:
                continue
            
            recipe_links = soup.select('div.recipe a') or soup.select('a.recipe-link')
            recipe_urls = []
            for link in recipe_links[:max_per_keyword]:
                href = link.get('href', '')
                if href and '/recipe/' in href:
                    if not href.startswith('http'):
                        href = urljoin(base_url, href)
                    recipe_urls.append(href)
            
            for recipe_url in recipe_urls:
                if recipe_url in self.existing_ids:
                    continue
                self.crawl_xiachufang_recipe(recipe_url, keyword)
                time.sleep(random.uniform(1, 2))
    
    def crawl_xiachufang_recipe(self, url: str, keyword: str):
        print(f"  爬取: {url}")
        soup = self.get_page(url)
        if not soup:
            self.failed_urls.append(url)
            return
        
        try:
            name = ""
            name_tag = soup.find('h1') or soup.find('span', class_='recipe-title')
            if name_tag:
                name = name_tag.get_text(strip=True)
            
            if not name:
                name = keyword
            
            recipe_id = hashlib.md5(url.encode()).hexdigest()[:12]
            
            description = ""
            desc_tag = soup.find('div', class_='recipe-desc') or soup.find('p', class_='desc')
            if desc_tag:
                description = desc_tag.get_text(strip=True)
            
            main_ingredients = []
            auxiliary_ingredients = []
            seasonings = []
            
            ing_sections = soup.select('div.ings') or soup.select('div.ingredient-list')
            for section in ing_sections:
                items = section.select('tr') or section.select('li')
                for item in items:
                    name_tag = item.select_one('.name') or item.select_one('td:first-child')
                    if name_tag:
                        ing_name = name_tag.get_text(strip=True)
                        ing_name = re.sub(r'\d+[克g毫升ml斤两勺]', '', ing_name).strip()
                        if ing_name and len(ing_name) > 1:
                            seasoning_keywords = ['盐', '酱油', '醋', '糖', '料酒', '胡椒', '孜然', 
                                                 '辣椒', '花椒', '八角', '桂皮', '香叶', '蚝油', 
                                                 '生抽', '老抽', '鸡精', '味精', '淀粉']
                            if any(kw in ing_name for kw in seasoning_keywords):
                                seasonings.append(ing_name)
                            else:
                                main_ingredients.append(ing_name)
            
            steps = []
            step_divs = soup.select('div.steps') or soup.select('div.step')
            for idx, step_div in enumerate(step_divs):
                step_text = step_div.get_text(strip=True)
                step_img = ""
                img_tag = step_div.find('img')
                if img_tag:
                    step_img = img_tag.get('src', '') or img_tag.get('data-src', '')
                
                if step_text and len(step_text) > 5:
                    steps.append({
                        'step': idx + 1,
                        'content': step_text,
                        'image': step_img
                    })
            
            if not steps:
                step_items = soup.select('li.step') or soup.select('div.recipe-step')
                for idx, item in enumerate(step_items):
                    text_elem = item.select_one('.text') or item
                    step_text = text_elem.get_text(strip=True)
                    if step_text and len(step_text) > 5:
                        steps.append({
                            'step': idx + 1,
                            'content': step_text,
                            'image': ''
                        })
            
            image_url = ""
            main_img = soup.select_one('div.recipe-cover img') or soup.select_one('.main-photo img')
            if main_img:
                image_url = main_img.get('src', '') or main_img.get('data-src', '')
            
            local_image_path = ""
            if image_url:
                local_image_path = self.download_image(image_url, recipe_id)
            
            tips = []
            tip_tag = soup.find('div', class_='tip') or soup.find('div', class_='recipe-tip')
            if tip_tag:
                tip_text = tip_tag.get_text(strip=True)
                if tip_text:
                    tips.append(tip_text)
            
            cuisine_type = "家常菜"
            for cuisine, kws in self.cuisine_keywords.items():
                if any(kw in name or kw in description for kw in kws):
                    cuisine_type = cuisine
                    break
            
            efficacy = []
            full_text = description + " " + " ".join([s.get('content', '') for s in steps])
            for eff_name, kws in self.efficacy_keywords.items():
                if any(kw in full_text for kw in kws):
                    efficacy.append(eff_name)
            
            recipe = EnhancedRecipe(
                recipe_id=recipe_id,
                name=name,
                cuisine_type=cuisine_type,
                main_ingredients=list(dict.fromkeys(main_ingredients)),
                auxiliary_ingredients=list(dict.fromkeys(auxiliary_ingredients)),
                seasonings=list(dict.fromkeys(seasonings)),
                steps=steps,
                description=description,
                image_url=image_url,
                local_image_path=local_image_path,
                source_url=url,
                tags=[keyword],
                difficulty="普通",
                cooking_time="",
                servings="",
                flavor="",
                nutrition={},
                efficacy=efficacy,
                suitable_people=[],
                taboos=[],
                tips=tips,
                calories="",
                protein="",
                fat="",
                carbs="",
                source="xiachufang"
            )
            
            self.recipes.append(recipe)
            self.existing_ids.add(url)
            print(f"    成功: {name}")
            
        except Exception as e:
            print(f"    解析失败: {e}")
            self.failed_urls.append(url)
    
    def crawl_meishij(self, keywords: List[str], max_per_keyword: int = 5):
        print("\n爬取美食杰数据...")
        base_url = "https://www.meishij.net"
        
        for keyword in keywords:
            print(f"\n搜索: {keyword}")
            search_url = f"{base_url}/search/{quote(keyword)}/"
            soup = self.get_page(search_url)
            
            if not soup:
                continue
            
            recipe_links = soup.select('div.listtyle1 a') or soup.select('a.recipe-list-item')
            recipe_urls = []
            for link in recipe_links[:max_per_keyword]:
                href = link.get('href', '')
                if href and '/recipe/' in href:
                    if not href.startswith('http'):
                        href = urljoin(base_url, href)
                    recipe_urls.append(href)
            
            for recipe_url in recipe_urls:
                if recipe_url in self.existing_ids:
                    continue
                self.crawl_meishij_recipe(recipe_url, keyword)
                time.sleep(random.uniform(1, 2))
    
    def crawl_meishij_recipe(self, url: str, keyword: str):
        print(f"  爬取: {url}")
        soup = self.get_page(url)
        if not soup:
            self.failed_urls.append(url)
            return
        
        try:
            name = ""
            name_tag = soup.find('h1') or soup.find('div', class_='recipe-title')
            if name_tag:
                name = name_tag.get_text(strip=True)
            
            if not name:
                name = keyword
            
            recipe_id = hashlib.md5(url.encode()).hexdigest()[:12]
            
            description = ""
            desc_tag = soup.find('div', class_='recipe-content') or soup.find('div', class_='recipe-desc')
            if desc_tag:
                description = desc_tag.get_text(strip=True)[:500]
            
            main_ingredients = []
            auxiliary_ingredients = []
            seasonings = []
            
            text_content = soup.get_text()
            main_match = re.search(r'主料[：:]\s*([^\n]+)', text_content)
            if main_match:
                items = re.split(r'[、,，]+', main_match.group(1))
                for item in items:
                    item = re.sub(r'\d+[克g毫升ml斤两]', '', item).strip()
                    if item and len(item) > 1:
                        main_ingredients.append(item)
            
            aux_match = re.search(r'辅料[：:]\s*([^\n]+)', text_content)
            if aux_match:
                items = re.split(r'[、,，]+', aux_match.group(1))
                for item in items:
                    item = re.sub(r'\d+[克g毫升ml斤两]', '', item).strip()
                    if item and len(item) > 1:
                        auxiliary_ingredients.append(item)
            
            steps = []
            step_divs = soup.select('div.step') or soup.select('div.recipe-step')
            for idx, step_div in enumerate(step_divs):
                step_text = step_div.get_text(strip=True)
                if step_text and len(step_text) > 5:
                    steps.append({
                        'step': idx + 1,
                        'content': step_text,
                        'image': ''
                    })
            
            if not steps:
                step_pattern = r'(\d+)[、.．:：]\s*([^\n]+)'
                matches = re.findall(step_pattern, text_content)
                for step_num, content in matches[:15]:
                    content = content.strip()
                    if content and len(content) > 5:
                        steps.append({
                            'step': int(step_num),
                            'content': content,
                            'image': ''
                        })
            
            image_url = ""
            main_img = soup.select_one('div.recipe-img img') or soup.select_one('.main-image img')
            if main_img:
                image_url = main_img.get('src', '') or main_img.get('data-src', '')
            
            local_image_path = ""
            if image_url:
                local_image_path = self.download_image(image_url, recipe_id)
            
            cuisine_type = "家常菜"
            for cuisine, kws in self.cuisine_keywords.items():
                if any(kw in name or kw in description for kw in kws):
                    cuisine_type = cuisine
                    break
            
            efficacy = []
            full_text = description + " " + " ".join([s.get('content', '') for s in steps])
            for eff_name, kws in self.efficacy_keywords.items():
                if any(kw in full_text for kw in kws):
                    efficacy.append(eff_name)
            
            recipe = EnhancedRecipe(
                recipe_id=recipe_id,
                name=name,
                cuisine_type=cuisine_type,
                main_ingredients=list(dict.fromkeys(main_ingredients)),
                auxiliary_ingredients=list(dict.fromkeys(auxiliary_ingredients)),
                seasonings=list(dict.fromkeys(seasonings)),
                steps=steps,
                description=description,
                image_url=image_url,
                local_image_path=local_image_path,
                source_url=url,
                tags=[keyword],
                difficulty="普通",
                cooking_time="",
                servings="",
                flavor="",
                nutrition={},
                efficacy=efficacy,
                suitable_people=[],
                taboos=[],
                tips=[],
                calories="",
                protein="",
                fat="",
                carbs="",
                source="meishij"
            )
            
            self.recipes.append(recipe)
            self.existing_ids.add(url)
            print(f"    成功: {name}")
            
        except Exception as e:
            print(f"    解析失败: {e}")
            self.failed_urls.append(url)
    
    def crawl_built_in_data(self):
        print("\n使用内置菜谱数据...")
        
        built_in_recipes = [
            {
                "name": "红烧肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["五花肉", "冰糖", "生抽", "老抽", "料酒"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮", "香叶"],
                "seasonings": ["盐", "鸡精"],
                "steps": [
                    {"step": 1, "content": "五花肉切块，冷水下锅焯水去血沫，捞出洗净备用"},
                    {"step": 2, "content": "锅中放少许油，加入冰糖小火炒出糖色"},
                    {"step": 3, "content": "放入五花肉翻炒上色，加入葱姜八角桂皮香叶"},
                    {"step": 4, "content": "加入料酒、生抽、老抽翻炒均匀"},
                    {"step": 5, "content": "加入没过肉的热水，大火烧开后转小火炖1小时"},
                    {"step": 6, "content": "大火收汁，加盐调味即可出锅"}
                ],
                "description": "红烧肉是一道经典的中国家常菜，以五花肉为主料，色泽红亮，肥而不腻，入口即化。具有补气养血、滋阴润燥的功效。",
                "efficacy": ["补气", "补血", "滋阴"],
                "flavor": "咸鲜微甜",
                "difficulty": "普通",
                "cooking_time": "90分钟",
                "calories": "450千卡/100g"
            },
            {
                "name": "宫保鸡丁",
                "cuisine_type": "川菜",
                "main_ingredients": ["鸡胸肉", "花生米", "干辣椒", "花椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "黄瓜", "胡萝卜"],
                "seasonings": ["生抽", "老抽", "料酒", "醋", "糖", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "鸡胸肉切丁，加料酒、生抽、淀粉腌制15分钟"},
                    {"step": 2, "content": "调碗汁：生抽、老抽、醋、糖、盐、淀粉、水混合"},
                    {"step": 3, "content": "花生米炸至金黄酥脆备用"},
                    {"step": 4, "content": "锅中放油，爆香花椒和干辣椒"},
                    {"step": 5, "content": "放入鸡丁滑炒至变色，加入葱姜蒜爆香"},
                    {"step": 6, "content": "倒入碗汁翻炒均匀，最后加入花生米即可"}
                ],
                "description": "宫保鸡丁是一道闻名中外的经典川菜，鸡肉鲜嫩，花生酥脆，麻辣鲜香，酸甜适口。具有温中益气、补精填髓的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "麻辣酸甜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "麻婆豆腐",
                "cuisine_type": "川菜",
                "main_ingredients": ["嫩豆腐", "猪肉末"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "豆瓣酱"],
                "seasonings": ["花椒粉", "辣椒粉", "生抽", "料酒", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "豆腐切块，用盐水焯烫后捞出沥干"},
                    {"step": 2, "content": "锅中放油，炒香肉末至变色"},
                    {"step": 3, "content": "加入豆瓣酱炒出红油，加入葱姜蒜末"},
                    {"step": 4, "content": "加入适量水，放入豆腐块轻轻推动"},
                    {"step": 5, "content": "加生抽、料酒调味，用水淀粉勾芡"},
                    {"step": 6, "content": "撒上花椒粉和葱花即可出锅"}
                ],
                "description": "麻婆豆腐是四川传统名菜，具有麻、辣、烫、嫩、酥、香的特点。豆腐富含蛋白质，有清热润燥、生津止渴的功效。",
                "efficacy": ["清热", "养胃"],
                "flavor": "麻辣",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "水煮鱼",
                "cuisine_type": "川菜",
                "main_ingredients": ["草鱼", "豆芽", "生菜"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["豆瓣酱", "料酒", "盐", "淀粉", "蛋清"],
                "steps": [
                    {"step": 1, "content": "草鱼处理干净，片成鱼片，加料酒、盐、蛋清、淀粉腌制"},
                    {"step": 2, "content": "豆芽、生菜焯水后铺在盆底"},
                    {"step": 3, "content": "锅中放油，炒香豆瓣酱和葱姜蒜"},
                    {"step": 4, "content": "加入适量水烧开，放入鱼骨煮5分钟"},
                    {"step": 5, "content": "放入鱼片煮至变色，连汤倒入盆中"},
                    {"step": 6, "content": "撒上干辣椒和花椒，浇上热油即可"}
                ],
                "description": "水煮鱼是川菜代表菜之一，鱼肉鲜嫩，麻辣鲜香。鱼肉富含优质蛋白质和不饱和脂肪酸，有健脑益智、保护心血管的功效。",
                "efficacy": ["增强免疫力", "补气"],
                "flavor": "麻辣",
                "difficulty": "较难",
                "cooking_time": "45分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "糖醋排骨",
                "cuisine_type": "家常菜",
                "main_ingredients": ["排骨", "白糖", "醋"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "料酒", "盐", "番茄酱"],
                "steps": [
                    {"step": 1, "content": "排骨斩小块，冷水下锅焯水去血沫"},
                    {"step": 2, "content": "锅中放油，将排骨炸至金黄捞出"},
                    {"step": 3, "content": "调糖醋汁：白糖、醋、生抽、料酒、番茄酱混合"},
                    {"step": 4, "content": "锅中留底油，放入葱姜蒜爆香"},
                    {"step": 5, "content": "放入排骨，倒入糖醋汁翻炒均匀"},
                    {"step": 6, "content": "加适量水焖煮15分钟，大火收汁即可"}
                ],
                "description": "糖醋排骨是一道经典家常菜，色泽红亮，酸甜可口，外酥里嫩。排骨富含钙质和蛋白质，有滋阴润燥、益精补血的功效。",
                "efficacy": ["补血", "滋阴"],
                "flavor": "酸甜",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "320千卡/100g"
            },
            {
                "name": "东坡肉",
                "cuisine_type": "浙菜",
                "main_ingredients": ["五花肉", "黄酒", "冰糖"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "老抽"],
                "steps": [
                    {"step": 1, "content": "五花肉切成方块，用棉线绑好"},
                    {"step": 2, "content": "砂锅底部铺上葱段和姜片"},
                    {"step": 3, "content": "肉块皮朝下码放，加入黄酒没过肉"},
                    {"step": 4, "content": "加入冰糖、生抽、老抽"},
                    {"step": 5, "content": "大火烧开后转小火炖2小时"},
                    {"step": 6, "content": "将肉翻面，再炖30分钟，收汁即可"}
                ],
                "description": "东坡肉是杭州名菜，相传为苏东坡所创。肉色红亮，酥烂而形不碎，香糯而不腻口。具有滋阴润燥、补肾养血的功效。",
                "efficacy": ["滋阴", "补肾", "补血"],
                "flavor": "咸鲜微甜",
                "difficulty": "较难",
                "cooking_time": "150分钟",
                "calories": "480千卡/100g"
            },
            {
                "name": "佛跳墙",
                "cuisine_type": "闽菜",
                "main_ingredients": ["鲍鱼", "海参", "鱼翅", "花胶", "干贝"],
                "auxiliary_ingredients": ["香菇", "冬笋", "火腿", "鸡肉", "排骨"],
                "seasonings": ["黄酒", "盐", "高汤"],
                "steps": [
                    {"step": 1, "content": "鲍鱼、海参、鱼翅、花胶提前泡发处理"},
                    {"step": 2, "content": "鸡肉、排骨焯水备用"},
                    {"step": 3, "content": "将所有食材分层码入坛中"},
                    {"step": 4, "content": "加入高汤和黄酒，封好坛口"},
                    {"step": 5, "content": "上笼蒸3-4小时"},
                    {"step": 6, "content": "开坛加盐调味即可"}
                ],
                "description": "佛跳墙是福建名菜，用料考究，营养丰富。具有滋阴补肾、养血润燥、增强免疫力的功效，适合体虚者食用。",
                "efficacy": ["滋阴", "补肾", "增强免疫力", "补血"],
                "flavor": "鲜美",
                "difficulty": "极难",
                "cooking_time": "4小时以上",
                "calories": "200千卡/100g"
            },
            {
                "name": "银耳莲子汤",
                "cuisine_type": "甜品",
                "main_ingredients": ["银耳", "莲子", "红枣", "枸杞"],
                "auxiliary_ingredients": ["冰糖"],
                "seasonings": [],
                "steps": [
                    {"step": 1, "content": "银耳提前泡发，撕成小朵"},
                    {"step": 2, "content": "莲子去心，红枣洗净"},
                    {"step": 3, "content": "锅中加适量水，放入银耳大火煮开"},
                    {"step": 4, "content": "转小火炖30分钟至银耳出胶"},
                    {"step": 5, "content": "加入莲子和红枣继续炖20分钟"},
                    {"step": 6, "content": "加入冰糖和枸杞，再煮5分钟即可"}
                ],
                "description": "银耳莲子汤是一道养生甜品，具有滋阴润肺、养心安神的功效。适合秋季食用，可改善皮肤干燥、失眠多梦等症状。",
                "efficacy": ["滋阴", "润肺", "安神", "美容"],
                "flavor": "清甜",
                "difficulty": "简单",
                "cooking_time": "60分钟",
                "calories": "80千卡/100g",
                "suitable_people": ["女性", "老人", "失眠者"]
            },
            {
                "name": "清蒸鲈鱼",
                "cuisine_type": "粤菜",
                "main_ingredients": ["鲈鱼"],
                "auxiliary_ingredients": ["葱", "姜", "红椒"],
                "seasonings": ["蒸鱼豉油", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "鲈鱼处理干净，两面划几刀"},
                    {"step": 2, "content": "鱼身抹盐和料酒，腌制10分钟"},
                    {"step": 3, "content": "鱼身铺上葱姜丝"},
                    {"step": 4, "content": "水开后放入鱼，大火蒸8-10分钟"},
                    {"step": 5, "content": "倒掉蒸出的水，去掉葱姜"},
                    {"step": 6, "content": "铺上新的葱丝红椒丝，淋上热油和蒸鱼豉油"}
                ],
                "description": "清蒸鲈鱼是粤菜经典做法，鱼肉鲜嫩，原汁原味。鲈鱼富含蛋白质和DHA，有健脑益智、健脾益气的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "剁椒鱼头",
                "cuisine_type": "湘菜",
                "main_ingredients": ["鱼头", "剁椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "豆豉"],
                "seasonings": ["料酒", "盐", "蒸鱼豉油"],
                "steps": [
                    {"step": 1, "content": "鱼头对半切开，洗净沥干"},
                    {"step": 2, "content": "鱼头抹盐和料酒腌制15分钟"},
                    {"step": 3, "content": "剁椒加蒜末、豆豉拌匀"},
                    {"step": 4, "content": "将剁椒铺在鱼头上"},
                    {"step": 5, "content": "水开后放入鱼头，大火蒸12分钟"},
                    {"step": 6, "content": "撒上葱花，淋热油即可"}
                ],
                "description": "剁椒鱼头是湘菜代表菜，鱼肉鲜嫩，剁椒香辣。鱼头富含胶原蛋白和DHA，有健脑益智、美容养颜的功效。",
                "efficacy": ["美容", "增强免疫力"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "松鼠桂鱼",
                "cuisine_type": "苏菜",
                "main_ingredients": ["桂鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青豆", "玉米"],
                "seasonings": ["番茄酱", "白糖", "醋", "料酒", "淀粉"],
                "steps": [
                    {"step": 1, "content": "桂鱼处理干净，去骨留头尾"},
                    {"step": 2, "content": "鱼肉切花刀，用料酒、盐腌制"},
                    {"step": 3, "content": "鱼身拍满淀粉，使花刀散开"},
                    {"step": 4, "content": "油温七成热，将鱼炸至金黄定型"},
                    {"step": 5, "content": "调糖醋汁：番茄酱、白糖、醋、水煮开"},
                    {"step": 6, "content": "勾芡后浇在鱼身上，撒上青豆玉米"}
                ],
                "description": "松鼠桂鱼是苏州名菜，因形似松鼠而得名。外酥里嫩，酸甜可口。桂鱼富含优质蛋白，有补气血、益脾胃的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "酸甜",
                "difficulty": "较难",
                "cooking_time": "40分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "枸杞炖鸡汤",
                "cuisine_type": "汤",
                "main_ingredients": ["土鸡", "枸杞", "红枣"],
                "auxiliary_ingredients": ["姜", "葱"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "土鸡切块，焯水去血沫"},
                    {"step": 2, "content": "红枣洗净，姜切片"},
                    {"step": 3, "content": "将鸡块、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开撇去浮沫"},
                    {"step": 5, "content": "转小火炖1.5小时"},
                    {"step": 6, "content": "加入红枣和枸杞，再炖30分钟，加盐调味"}
                ],
                "description": "枸杞炖鸡汤是一道滋补汤品，具有补气养血、滋阴补肾、明目的功效。适合体虚乏力、气血不足者食用。",
                "efficacy": ["补气", "补血", "滋阴", "补肾"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "120分钟",
                "calories": "150千卡/100g",
                "suitable_people": ["体虚者", "老人", "女性"]
            },
            {
                "name": "可乐鸡翅",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鸡翅", "可乐"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "鸡翅两面划刀，便于入味"},
                    {"step": 2, "content": "锅中放油，将鸡翅煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "倒入可乐没过鸡翅"},
                    {"step": 5, "content": "加入生抽、老抽、料酒"},
                    {"step": 6, "content": "大火烧开后转中火炖20分钟，大火收汁即可"}
                ],
                "description": "可乐鸡翅是一道简单易做的家常菜，色泽红亮，甜咸适口，深受年轻人喜爱。鸡翅富含胶原蛋白，有美容养颜的功效。",
                "efficacy": ["美容"],
                "flavor": "甜咸",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "红烧茄子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["茄子"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒"],
                "seasonings": ["生抽", "老抽", "糖", "醋", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "茄子切滚刀块，撒盐腌制10分钟"},
                    {"step": 2, "content": "挤干茄子水分，裹上淀粉"},
                    {"step": 3, "content": "锅中放油，将茄子炸至金黄捞出"},
                    {"step": 4, "content": "调碗汁：生抽、老抽、糖、醋、淀粉、水"},
                    {"step": 5, "content": "锅中留底油，爆香葱姜蒜"},
                    {"step": 6, "content": "放入茄子和青椒，倒入碗汁翻炒均匀"}
                ],
                "description": "红烧茄子是一道经典家常菜，茄子软糯入味，色泽红亮。茄子富含维生素P，有保护心血管、抗衰老的功效。",
                "efficacy": ["清热", "美容"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "80千卡/100g"
            },
            {
                "name": "山药排骨汤",
                "cuisine_type": "汤",
                "main_ingredients": ["排骨", "山药"],
                "auxiliary_ingredients": ["姜", "葱", "枸杞"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "排骨焯水去血沫，洗净备用"},
                    {"step": 2, "content": "山药去皮切滚刀块，泡水防氧化"},
                    {"step": 3, "content": "将排骨、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开转小火炖1小时"},
                    {"step": 5, "content": "加入山药继续炖30分钟"},
                    {"step": 6, "content": "加盐调味，撒上枸杞和葱花"}
                ],
                "description": "山药排骨汤是一道滋补汤品，山药健脾益胃，排骨补钙养血。具有健脾养胃、补肾益精的功效，适合脾胃虚弱者食用。",
                "efficacy": ["养胃", "补肾", "补气"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "100分钟",
                "calories": "160千卡/100g",
                "suitable_people": ["脾胃虚弱者", "老人", "儿童"]
            },
            {
                "name": "酸辣土豆丝",
                "cuisine_type": "家常菜",
                "main_ingredients": ["土豆"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "青椒", "红椒"],
                "seasonings": ["醋", "盐", "鸡精"],
                "steps": [
                    {"step": 1, "content": "土豆切丝，用清水浸泡去除淀粉"},
                    {"step": 2, "content": "青红椒切丝，葱姜蒜切末"},
                    {"step": 3, "content": "锅中放油，爆香干辣椒和葱姜蒜"},
                    {"step": 4, "content": "放入土豆丝大火翻炒"},
                    {"step": 5, "content": "加入青红椒丝继续翻炒"},
                    {"step": 6, "content": "加醋、盐、鸡精调味，翻炒均匀即可"}
                ],
                "description": "酸辣土豆丝是一道经典家常菜，口感爽脆，酸辣开胃。土豆富含淀粉和维生素C，有和中养胃、健脾利湿的功效。",
                "efficacy": ["养胃", "消食"],
                "flavor": "酸辣",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "70千卡/100g"
            },
            {
                "name": "西湖牛肉羹",
                "cuisine_type": "浙菜",
                "main_ingredients": ["牛肉", "豆腐", "香菇"],
                "auxiliary_ingredients": ["香菜", "蛋清"],
                "seasonings": ["盐", "胡椒粉", "料酒", "淀粉", "香油"],
                "steps": [
                    {"step": 1, "content": "牛肉切末，加料酒、盐腌制"},
                    {"step": 2, "content": "豆腐、香菇切小丁"},
                    {"step": 3, "content": "锅中加水烧开，放入牛肉末滑散"},
                    {"step": 4, "content": "加入豆腐丁和香菇丁煮开"},
                    {"step": 5, "content": "用水淀粉勾芡，淋入蛋清"},
                    {"step": 6, "content": "加盐、胡椒粉调味，撒香菜淋香油"}
                ],
                "description": "西湖牛肉羹是杭州传统名菜，汤色清亮，牛肉鲜嫩，豆腐滑嫩。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "90千卡/100g"
            },
            {
                "name": "红枣桂圆汤",
                "cuisine_type": "甜品",
                "main_ingredients": ["红枣", "桂圆", "枸杞"],
                "auxiliary_ingredients": ["红糖"],
                "seasonings": [],
                "steps": [
                    {"step": 1, "content": "红枣洗净去核"},
                    {"step": 2, "content": "桂圆去壳取肉"},
                    {"step": 3, "content": "锅中加适量水，放入红枣和桂圆"},
                    {"step": 4, "content": "大火烧开后转小火煮20分钟"},
                    {"step": 5, "content": "加入红糖搅拌至融化"},
                    {"step": 6, "content": "最后加入枸杞煮2分钟即可"}
                ],
                "description": "红枣桂圆汤是一道补血养颜的甜品，适合女性食用。具有补血安神、美容养颜的功效，可改善面色苍白、失眠多梦。",
                "efficacy": ["补血", "安神", "美容"],
                "flavor": "清甜",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "120千卡/100g",
                "suitable_people": ["女性", "贫血者", "失眠者"]
            },
            {
                "name": "干锅花菜",
                "cuisine_type": "家常菜",
                "main_ingredients": ["花菜", "五花肉"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "青红椒"],
                "seasonings": ["豆瓣酱", "生抽", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "花菜掰成小朵，焯水备用"},
                    {"step": 2, "content": "五花肉切片，青红椒切块"},
                    {"step": 3, "content": "锅中放油，煸炒五花肉至出油"},
                    {"step": 4, "content": "加入豆瓣酱、干辣椒、葱姜蒜爆香"},
                    {"step": 5, "content": "放入花菜大火翻炒"},
                    {"step": 6, "content": "加入青红椒、生抽、盐、糖调味翻炒均匀"}
                ],
                "description": "干锅花菜是一道下饭家常菜，花菜爽脆，五花肉香而不腻。花菜富含维生素C和膳食纤维，有增强免疫力的功效。",
                "efficacy": ["增强免疫力"],
                "flavor": "香辣",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "冰糖雪梨",
                "cuisine_type": "甜品",
                "main_ingredients": ["雪梨", "冰糖"],
                "auxiliary_ingredients": ["枸杞", "银耳"],
                "seasonings": [],
                "steps": [
                    {"step": 1, "content": "雪梨洗净，顶部切开做盖，挖去梨核"},
                    {"step": 2, "content": "梨盅内放入冰糖"},
                    {"step": 3, "content": "盖上梨盖，用牙签固定"},
                    {"step": 4, "content": "放入蒸锅，大火蒸30分钟"},
                    {"step": 5, "content": "取出后加入泡发的银耳和枸杞"},
                    {"step": 6, "content": "继续蒸10分钟即可"}
                ],
                "description": "冰糖雪梨是一道润肺止咳的甜品，适合秋冬季节食用。具有润肺止咳、清热化痰的功效，对咳嗽痰多有很好的缓解作用。",
                "efficacy": ["润肺", "清热", "安神"],
                "flavor": "清甜",
                "difficulty": "简单",
                "cooking_time": "45分钟",
                "calories": "60千卡/100g",
                "suitable_people": ["咳嗽者", "老人", "儿童"]
            },
            {
                "name": "回锅肉",
                "cuisine_type": "川菜",
                "main_ingredients": ["五花肉", "青蒜", "青椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["豆瓣酱", "甜面酱", "生抽", "料酒", "糖"],
                "steps": [
                    {"step": 1, "content": "五花肉冷水下锅，加葱姜煮至八成熟，捞出晾凉切薄片"},
                    {"step": 2, "content": "青蒜、青椒切段备用"},
                    {"step": 3, "content": "锅中放少许油，放入肉片煸炒出油，呈灯盏窝状"},
                    {"step": 4, "content": "加入豆瓣酱炒出红油"},
                    {"step": 5, "content": "加入甜面酱、生抽、料酒、糖调味"},
                    {"step": 6, "content": "加入青蒜和青椒翻炒至断生即可"}
                ],
                "description": "回锅肉是四川传统名菜，肉片软糯，肥而不腻，香辣适口。具有补气养血、滋阴润燥的功效。",
                "efficacy": ["补气", "补血", "滋阴"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "400千卡/100g"
            },
            {
                "name": "鱼香肉丝",
                "cuisine_type": "川菜",
                "main_ingredients": ["猪里脊肉", "木耳", "胡萝卜", "青椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["豆瓣酱", "醋", "糖", "生抽", "料酒", "淀粉"],
                "steps": [
                    {"step": 1, "content": "里脊肉切丝，加料酒、盐、淀粉腌制15分钟"},
                    {"step": 2, "content": "木耳泡发切丝，胡萝卜、青椒切丝"},
                    {"step": 3, "content": "调鱼香汁：醋、糖、生抽、淀粉、水混合"},
                    {"step": 4, "content": "锅中放油，滑炒肉丝至变色盛出"},
                    {"step": 5, "content": "锅中留油，炒香豆瓣酱和葱姜蒜"},
                    {"step": 6, "content": "放入配菜翻炒，倒入肉丝和鱼香汁炒匀"}
                ],
                "description": "鱼香肉丝是川菜代表菜之一，酸甜咸辣，肉丝嫩滑。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "酸甜咸辣",
                "difficulty": "普通",
                "cooking_time": "25分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "酸菜鱼",
                "cuisine_type": "川菜",
                "main_ingredients": ["草鱼", "酸菜"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["料酒", "盐", "淀粉", "蛋清", "白胡椒粉"],
                "steps": [
                    {"step": 1, "content": "草鱼处理干净，片成鱼片，加料酒、盐、蛋清、淀粉腌制"},
                    {"step": 2, "content": "酸菜洗净切段，焯水去咸味"},
                    {"step": 3, "content": "锅中放油，炒香酸菜和葱姜蒜"},
                    {"step": 4, "content": "加入适量水，放入鱼骨煮10分钟"},
                    {"step": 5, "content": "捞出鱼骨，放入鱼片煮至变色"},
                    {"step": 6, "content": "撒上干辣椒和花椒，浇热油即可"}
                ],
                "description": "酸菜鱼是四川名菜，鱼肉鲜嫩，酸菜爽口，酸辣开胃。具有开胃消食、补充蛋白质的功效。",
                "efficacy": ["消食", "增强免疫力"],
                "flavor": "酸辣",
                "difficulty": "较难",
                "cooking_time": "45分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "口水鸡",
                "cuisine_type": "川菜",
                "main_ingredients": ["三黄鸡"],
                "auxiliary_ingredients": ["花生米", "芝麻", "葱", "姜", "蒜", "黄瓜"],
                "seasonings": ["辣椒油", "花椒油", "生抽", "醋", "糖", "料酒", "芝麻酱"],
                "steps": [
                    {"step": 1, "content": "三黄鸡冷水下锅，加葱姜料酒煮至熟透，捞出过冰水"},
                    {"step": 2, "content": "鸡肉切块码盘，黄瓜切丝垫底"},
                    {"step": 3, "content": "调口水汁：辣椒油、花椒油、生抽、醋、糖、芝麻酱混合"},
                    {"step": 4, "content": "将口水汁淋在鸡肉上"},
                    {"step": 5, "content": "撒上花生碎、芝麻、葱花"},
                    {"step": 6, "content": "静置10分钟入味即可"}
                ],
                "description": "口水鸡是四川传统凉菜，鸡肉嫩滑，麻辣鲜香。具有温中益气、补精填髓的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "辣子鸡",
                "cuisine_type": "川菜",
                "main_ingredients": ["鸡肉", "干辣椒", "花椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "花生米"],
                "seasonings": ["料酒", "生抽", "盐", "糖", "淀粉"],
                "steps": [
                    {"step": 1, "content": "鸡肉切小块，加料酒、生抽、盐、淀粉腌制30分钟"},
                    {"step": 2, "content": "干辣椒剪段，花椒备用"},
                    {"step": 3, "content": "锅中放油，将鸡块炸至金黄酥脆捞出"},
                    {"step": 4, "content": "锅中留少许油，放入干辣椒和花椒炒香"},
                    {"step": 5, "content": "放入葱姜蒜爆香"},
                    {"step": 6, "content": "倒入鸡块翻炒，加盐、糖调味，撒花生米即可"}
                ],
                "description": "辣子鸡是川菜经典菜品，鸡肉酥脆，麻辣鲜香。具有温中益气、补精填髓的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "35分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "毛血旺",
                "cuisine_type": "川菜",
                "main_ingredients": ["鸭血", "毛肚", "午餐肉", "豆芽"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["豆瓣酱", "火锅底料", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "鸭血切块，毛肚切片，午餐肉切片"},
                    {"step": 2, "content": "豆芽焯水后铺在盆底"},
                    {"step": 3, "content": "锅中放油，炒香豆瓣酱和火锅底料"},
                    {"step": 4, "content": "加入适量水烧开，放入鸭血煮5分钟"},
                    {"step": 5, "content": "放入毛肚和午餐肉煮2分钟，连汤倒入盆中"},
                    {"step": 6, "content": "撒上干辣椒和花椒，浇热油即可"}
                ],
                "description": "毛血旺是四川名菜，麻辣鲜香，食材丰富。具有补铁补血、增强免疫力的功效。",
                "efficacy": ["补血", "增强免疫力"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "夫妻肺片",
                "cuisine_type": "川菜",
                "main_ingredients": ["牛肉", "牛杂", "牛舌"],
                "auxiliary_ingredients": ["花生米", "芝麻", "葱", "香菜"],
                "seasonings": ["辣椒油", "花椒油", "生抽", "芝麻酱", "花椒粉", "白糖"],
                "steps": [
                    {"step": 1, "content": "牛肉、牛杂、牛舌卤熟后切片"},
                    {"step": 2, "content": "调汁：辣椒油、花椒油、生抽、芝麻酱、花椒粉、白糖混合"},
                    {"step": 3, "content": "将调汁淋在肉片上"},
                    {"step": 4, "content": "撒上花生碎和芝麻"},
                    {"step": 5, "content": "撒上葱花和香菜"},
                    {"step": 6, "content": "拌匀即可食用"}
                ],
                "description": "夫妻肺片是四川传统名菜，麻辣鲜香，口感软糯。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补血", "补气"],
                "flavor": "麻辣",
                "difficulty": "较难",
                "cooking_time": "60分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "蚂蚁上树",
                "cuisine_type": "川菜",
                "main_ingredients": ["粉丝", "猪肉末"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "糖"],
                "steps": [
                    {"step": 1, "content": "粉丝用温水泡软，沥干备用"},
                    {"step": 2, "content": "锅中放油，炒香肉末至变色"},
                    {"step": 3, "content": "加入豆瓣酱炒出红油，加入葱姜蒜"},
                    {"step": 4, "content": "加入适量水，放入粉丝翻炒"},
                    {"step": 5, "content": "加生抽、料酒、糖调味"},
                    {"step": 6, "content": "收汁后撒上葱花即可"}
                ],
                "description": "蚂蚁上树是川菜经典菜品，粉丝软糯，肉末香浓。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜微辣",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "担担面",
                "cuisine_type": "川菜",
                "main_ingredients": ["面条", "猪肉末"],
                "auxiliary_ingredients": ["芽菜", "花生米", "葱", "蒜"],
                "seasonings": ["芝麻酱", "辣椒油", "花椒油", "生抽", "醋", "糖"],
                "steps": [
                    {"step": 1, "content": "调碗底：芝麻酱、辣椒油、花椒油、生抽、醋、糖混合"},
                    {"step": 2, "content": "锅中放油，炒香肉末，加芽菜翻炒"},
                    {"step": 3, "content": "面条煮熟，捞入碗中"},
                    {"step": 4, "content": "加入适量煮面汤"},
                    {"step": 5, "content": "铺上肉末芽菜"},
                    {"step": 6, "content": "撒上花生碎和葱花即可"}
                ],
                "description": "担担面是四川传统面食，麻辣鲜香，面条劲道。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "麻辣",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "水煮肉片",
                "cuisine_type": "川菜",
                "main_ingredients": ["猪里脊肉", "豆芽", "生菜"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["豆瓣酱", "料酒", "盐", "淀粉", "蛋清"],
                "steps": [
                    {"step": 1, "content": "里脊肉切片，加料酒、盐、蛋清、淀粉腌制"},
                    {"step": 2, "content": "豆芽、生菜焯水后铺在盆底"},
                    {"step": 3, "content": "锅中放油，炒香豆瓣酱和葱姜蒜"},
                    {"step": 4, "content": "加入适量水烧开，加盐调味"},
                    {"step": 5, "content": "放入肉片煮至变色，连汤倒入盆中"},
                    {"step": 6, "content": "撒上干辣椒和花椒，浇热油即可"}
                ],
                "description": "水煮肉片是川菜经典菜品，肉片嫩滑，麻辣鲜香。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "白切鸡",
                "cuisine_type": "粤菜",
                "main_ingredients": ["三黄鸡"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "料酒", "香油", "沙姜粉"],
                "steps": [
                    {"step": 1, "content": "三黄鸡处理干净，冷水下锅，加葱姜料酒"},
                    {"step": 2, "content": "大火烧开后转小火煮15分钟"},
                    {"step": 3, "content": "关火焖20分钟，捞出过冰水"},
                    {"step": 4, "content": "鸡肉表面抹香油，切块码盘"},
                    {"step": 5, "content": "调蘸料：生抽、沙姜粉、葱油混合"},
                    {"step": 6, "content": "蘸料食用即可"}
                ],
                "description": "白切鸡是粤菜经典菜品，鸡肉嫩滑，原汁原味。具有温中益气、补精填髓的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "45分钟",
                "calories": "160千卡/100g"
            },
            {
                "name": "蜜汁叉烧",
                "cuisine_type": "粤菜",
                "main_ingredients": ["五花肉", "叉烧酱"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "蜂蜜", "白糖"],
                "steps": [
                    {"step": 1, "content": "五花肉切条，加叉烧酱、生抽、老抽、料酒腌制4小时"},
                    {"step": 2, "content": "烤箱预热200度"},
                    {"step": 3, "content": "肉条放入烤盘，烤20分钟"},
                    {"step": 4, "content": "取出刷蜂蜜，翻面再烤15分钟"},
                    {"step": 5, "content": "再次刷蜂蜜，烤5分钟上色"},
                    {"step": 6, "content": "取出切片即可"}
                ],
                "description": "蜜汁叉烧是粤菜经典烧腊，肉质软嫩，甜香可口。具有补气养血、滋阴润燥的功效。",
                "efficacy": ["补血", "滋阴"],
                "flavor": "甜咸",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "320千卡/100g"
            },
            {
                "name": "煲仔饭",
                "cuisine_type": "粤菜",
                "main_ingredients": ["大米", "腊肠", "腊肉"],
                "auxiliary_ingredients": ["青菜", "鸡蛋", "葱", "姜"],
                "seasonings": ["生抽", "老抽", "蚝油", "糖", "香油"],
                "steps": [
                    {"step": 1, "content": "大米洗净，加水浸泡30分钟"},
                    {"step": 2, "content": "砂锅刷油，放入大米和水，大火烧开"},
                    {"step": 3, "content": "水快干时，放入腊肠、腊肉切片"},
                    {"step": 4, "content": "打入鸡蛋，盖盖小火焖10分钟"},
                    {"step": 5, "content": "放入焯水的青菜"},
                    {"step": 6, "content": "淋上调好的酱汁，撒葱花即可"}
                ],
                "description": "煲仔饭是广东传统美食，米饭香软，腊味浓郁。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "45分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "虾饺",
                "cuisine_type": "粤菜",
                "main_ingredients": ["虾仁", "澄粉", "淀粉"],
                "auxiliary_ingredients": ["竹笋", "猪肥肉"],
                "seasonings": ["盐", "糖", "胡椒粉", "香油"],
                "steps": [
                    {"step": 1, "content": "虾仁切粒，加肥肉粒、竹笋粒、调料拌匀成馅"},
                    {"step": 2, "content": "澄粉和淀粉混合，加开水烫成面团"},
                    {"step": 3, "content": "面团分成小剂子，擀成薄皮"},
                    {"step": 4, "content": "包入虾馅，捏成弯梳形"},
                    {"step": 5, "content": "放入蒸笼，大火蒸5分钟"},
                    {"step": 6, "content": "趁热食用"}
                ],
                "description": "虾饺是粤式点心代表，皮薄馅鲜，晶莹剔透。具有补肾壮阳、滋阴养血的功效。",
                "efficacy": ["补肾", "滋阴"],
                "flavor": "鲜美",
                "difficulty": "较难",
                "cooking_time": "40分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "肠粉",
                "cuisine_type": "粤菜",
                "main_ingredients": ["粘米粉", "澄粉", "玉米淀粉"],
                "auxiliary_ingredients": ["鸡蛋", "虾仁", "牛肉", "葱花"],
                "seasonings": ["生抽", "蚝油", "糖", "香油"],
                "steps": [
                    {"step": 1, "content": "粘米粉、澄粉、玉米淀粉混合，加水调成粉浆"},
                    {"step": 2, "content": "平底盘刷油，倒入薄薄一层粉浆"},
                    {"step": 3, "content": "打入鸡蛋或放入虾仁、牛肉"},
                    {"step": 4, "content": "大火蒸2分钟至透明"},
                    {"step": 5, "content": "用刮板卷起成肠粉"},
                    {"step": 6, "content": "淋上酱汁即可"}
                ],
                "description": "肠粉是广东传统早餐，滑嫩爽口，馅料丰富。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "糖醋鲤鱼",
                "cuisine_type": "鲁菜",
                "main_ingredients": ["鲤鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["醋", "糖", "番茄酱", "生抽", "料酒", "淀粉"],
                "steps": [
                    {"step": 1, "content": "鲤鱼处理干净，两面划花刀，用料酒、盐腌制"},
                    {"step": 2, "content": "鱼身拍满淀粉"},
                    {"step": 3, "content": "油温七成热，将鱼炸至金黄定型捞出"},
                    {"step": 4, "content": "调糖醋汁：醋、糖、番茄酱、生抽、水混合"},
                    {"step": 5, "content": "锅中放油，炒香葱姜蒜，倒入糖醋汁煮开"},
                    {"step": 6, "content": "勾芡后浇在鱼上即可"}
                ],
                "description": "糖醋鲤鱼是鲁菜经典菜品，外酥里嫩，酸甜可口。具有健脾开胃、利水消肿的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "酸甜",
                "difficulty": "较难",
                "cooking_time": "40分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "九转大肠",
                "cuisine_type": "鲁菜",
                "main_ingredients": ["猪大肠"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "香菜"],
                "seasonings": ["醋", "糖", "酱油", "料酒", "胡椒粉", "肉桂粉", "砂仁粉"],
                "steps": [
                    {"step": 1, "content": "大肠反复清洗干净，焯水去腥"},
                    {"step": 2, "content": "大肠放入锅中，加葱姜料酒煮至软烂"},
                    {"step": 3, "content": "捞出切段，过油炸至金黄"},
                    {"step": 4, "content": "锅中放油，炒香葱姜蒜"},
                    {"step": 5, "content": "放入大肠，加醋、糖、酱油、胡椒粉等调味"},
                    {"step": 6, "content": "小火收汁，撒香菜即可"}
                ],
                "description": "九转大肠是鲁菜经典菜品，口感软糯，酸甜苦辣咸五味俱全。具有润肠通便的功效。",
                "efficacy": ["消食"],
                "flavor": "酸甜咸辣",
                "difficulty": "较难",
                "cooking_time": "90分钟",
                "calories": "250千卡/100g"
            },
            {
                "name": "葱烧海参",
                "cuisine_type": "鲁菜",
                "main_ingredients": ["海参", "大葱"],
                "auxiliary_ingredients": ["姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "蚝油", "糖", "淀粉"],
                "steps": [
                    {"step": 1, "content": "海参提前泡发处理干净"},
                    {"step": 2, "content": "大葱切段，炸至金黄捞出"},
                    {"step": 3, "content": "海参焯水去腥"},
                    {"step": 4, "content": "锅中放油，炒香姜蒜"},
                    {"step": 5, "content": "放入海参，加生抽、老抽、料酒、蚝油、糖调味"},
                    {"step": 6, "content": "放入葱段，勾芡收汁即可"}
                ],
                "description": "葱烧海参是鲁菜经典菜品，海参软糯，葱香浓郁。具有补肾益精、养血润燥的功效。",
                "efficacy": ["补肾", "补血", "滋阴"],
                "flavor": "咸鲜",
                "difficulty": "较难",
                "cooking_time": "60分钟",
                "calories": "80千卡/100g"
            },
            {
                "name": "德州扒鸡",
                "cuisine_type": "鲁菜",
                "main_ingredients": ["三黄鸡"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮", "花椒", "丁香"],
                "seasonings": ["生抽", "老抽", "料酒", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "三黄鸡处理干净，用生抽、老抽腌制上色"},
                    {"step": 2, "content": "油温七成热，将鸡炸至金黄捞出"},
                    {"step": 3, "content": "锅中放葱姜和香料炒香"},
                    {"step": 4, "content": "加入适量水，放入炸好的鸡"},
                    {"step": 5, "content": "加生抽、老抽、料酒、盐、糖调味"},
                    {"step": 6, "content": "小火焖煮2小时至酥烂即可"}
                ],
                "description": "德州扒鸡是山东名吃，肉质酥烂，骨肉分离，香味浓郁。具有温中益气、补精填髓的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "咸鲜",
                "difficulty": "较难",
                "cooking_time": "150分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "盐水鸭",
                "cuisine_type": "苏菜",
                "main_ingredients": ["鸭子"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "花椒"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "鸭子处理干净，用盐和花椒腌制24小时"},
                    {"step": 2, "content": "锅中加水，放入葱姜、八角、料酒烧开"},
                    {"step": 3, "content": "放入鸭子，大火烧开后转小火煮30分钟"},
                    {"step": 4, "content": "关火焖30分钟"},
                    {"step": 5, "content": "捞出晾凉"},
                    {"step": 6, "content": "切块即可食用"}
                ],
                "description": "盐水鸭是南京传统名菜，鸭肉鲜嫩，咸香适口。具有滋阴养胃、利水消肿的功效。",
                "efficacy": ["滋阴", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "大煮干丝",
                "cuisine_type": "苏菜",
                "main_ingredients": ["豆腐干", "火腿", "虾仁", "鸡丝"],
                "auxiliary_ingredients": ["笋", "香菇", "青菜", "葱", "姜"],
                "seasonings": ["盐", "鸡汤"],
                "steps": [
                    {"step": 1, "content": "豆腐干切成细丝，焯水去豆腥味"},
                    {"step": 2, "content": "火腿、笋、香菇切丝"},
                    {"step": 3, "content": "锅中放鸡汤，放入干丝煮5分钟"},
                    {"step": 4, "content": "放入火腿丝、笋丝、香菇丝"},
                    {"step": 5, "content": "放入虾仁和鸡丝煮熟"},
                    {"step": 6, "content": "加盐调味，撒青菜即可"}
                ],
                "description": "大煮干丝是扬州传统名菜，干丝细嫩，汤鲜味美。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "西湖醋鱼",
                "cuisine_type": "浙菜",
                "main_ingredients": ["草鱼"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["醋", "糖", "料酒", "生抽", "淀粉"],
                "steps": [
                    {"step": 1, "content": "草鱼处理干净，两面划花刀"},
                    {"step": 2, "content": "锅中加水、葱姜、料酒烧开"},
                    {"step": 3, "content": "放入鱼煮熟，捞出装盘"},
                    {"step": 4, "content": "调糖醋汁：醋、糖、生抽、水混合煮开"},
                    {"step": 5, "content": "勾芡后浇在鱼上"},
                    {"step": 6, "content": "撒上姜丝即可"}
                ],
                "description": "西湖醋鱼是杭州传统名菜，鱼肉鲜嫩，酸甜可口。具有健脾开胃、利水消肿的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "酸甜",
                "difficulty": "普通",
                "cooking_time": "25分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "龙井虾仁",
                "cuisine_type": "浙菜",
                "main_ingredients": ["虾仁", "龙井茶叶"],
                "auxiliary_ingredients": ["葱", "姜", "蛋清"],
                "seasonings": ["料酒", "盐", "淀粉", "香油"],
                "steps": [
                    {"step": 1, "content": "虾仁用蛋清、盐、淀粉腌制"},
                    {"step": 2, "content": "龙井茶叶用开水泡开"},
                    {"step": 3, "content": "锅中放油，滑炒虾仁至变色盛出"},
                    {"step": 4, "content": "锅中留油，放入葱姜爆香"},
                    {"step": 5, "content": "倒入虾仁和茶叶水翻炒"},
                    {"step": 6, "content": "加盐调味，淋香油即可"}
                ],
                "description": "龙井虾仁是杭州传统名菜，虾仁鲜嫩，茶香清雅。具有补肾壮阳、清热解毒的功效。",
                "efficacy": ["补肾", "清热"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "叫花鸡",
                "cuisine_type": "苏菜",
                "main_ingredients": ["三黄鸡"],
                "auxiliary_ingredients": ["香菇", "火腿", "葱", "姜", "荷叶", "黄泥"],
                "seasonings": ["生抽", "老抽", "料酒", "盐", "五香粉"],
                "steps": [
                    {"step": 1, "content": "三黄鸡处理干净，用调料腌制4小时"},
                    {"step": 2, "content": "鸡腹内填入香菇、火腿"},
                    {"step": 3, "content": "用荷叶包裹整只鸡"},
                    {"step": 4, "content": "外层裹上黄泥"},
                    {"step": 5, "content": "放入烤箱或火中烤2小时"},
                    {"step": 6, "content": "敲开泥壳，取出鸡肉即可"}
                ],
                "description": "叫花鸡是江苏传统名菜，鸡肉酥烂，香气扑鼻。具有温中益气、补精填髓的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "咸鲜",
                "difficulty": "较难",
                "cooking_time": "150分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "剁椒鱼头",
                "cuisine_type": "湘菜",
                "main_ingredients": ["鱼头", "剁椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "豆豉"],
                "seasonings": ["料酒", "盐", "蒸鱼豉油"],
                "steps": [
                    {"step": 1, "content": "鱼头对半切开，洗净沥干"},
                    {"step": 2, "content": "鱼头抹盐和料酒腌制15分钟"},
                    {"step": 3, "content": "剁椒加蒜末、豆豉拌匀"},
                    {"step": 4, "content": "将剁椒铺在鱼头上"},
                    {"step": 5, "content": "水开后放入鱼头，大火蒸12分钟"},
                    {"step": 6, "content": "撒上葱花，淋热油即可"}
                ],
                "description": "剁椒鱼头是湘菜代表菜，鱼肉鲜嫩，剁椒香辣。鱼头富含胶原蛋白和DHA，有健脑益智、美容养颜的功效。",
                "efficacy": ["美容", "增强免疫力"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "小炒肉",
                "cuisine_type": "湘菜",
                "main_ingredients": ["五花肉", "青椒", "红椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "五花肉切薄片，青红椒切块"},
                    {"step": 2, "content": "锅中放少许油，放入五花肉煸炒出油"},
                    {"step": 3, "content": "加入豆瓣酱炒出红油"},
                    {"step": 4, "content": "放入葱姜蒜爆香"},
                    {"step": 5, "content": "放入青红椒翻炒至断生"},
                    {"step": 6, "content": "加生抽、盐调味即可"}
                ],
                "description": "小炒肉是湘菜经典菜品，肉片香嫩，辣椒爽脆。具有补气养血、增进食欲的功效。",
                "efficacy": ["补气", "消食"],
                "flavor": "香辣",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "佛跳墙",
                "cuisine_type": "闽菜",
                "main_ingredients": ["鲍鱼", "海参", "鱼翅", "花胶", "干贝"],
                "auxiliary_ingredients": ["香菇", "冬笋", "火腿", "鸡肉", "排骨"],
                "seasonings": ["黄酒", "盐", "高汤"],
                "steps": [
                    {"step": 1, "content": "鲍鱼、海参、鱼翅、花胶提前泡发处理"},
                    {"step": 2, "content": "鸡肉、排骨焯水备用"},
                    {"step": 3, "content": "将所有食材分层码入坛中"},
                    {"step": 4, "content": "加入高汤和黄酒，封好坛口"},
                    {"step": 5, "content": "上笼蒸3-4小时"},
                    {"step": 6, "content": "开坛加盐调味即可"}
                ],
                "description": "佛跳墙是福建名菜，用料考究，营养丰富。具有滋阴补肾、养血润燥、增强免疫力的功效，适合体虚者食用。",
                "efficacy": ["滋阴", "补肾", "增强免疫力", "补血"],
                "flavor": "鲜美",
                "difficulty": "极难",
                "cooking_time": "4小时以上",
                "calories": "200千卡/100g"
            },
            {
                "name": "海蛎煎",
                "cuisine_type": "闽菜",
                "main_ingredients": ["海蛎", "鸡蛋", "红薯粉"],
                "auxiliary_ingredients": ["葱", "香菜"],
                "seasonings": ["盐", "胡椒粉", "甜辣酱"],
                "steps": [
                    {"step": 1, "content": "海蛎洗净沥干"},
                    {"step": 2, "content": "红薯粉加水调成粉浆"},
                    {"step": 3, "content": "海蛎加粉浆、鸡蛋、葱花、盐拌匀"},
                    {"step": 4, "content": "平底锅放油，倒入海蛎糊摊平"},
                    {"step": 5, "content": "煎至两面金黄"},
                    {"step": 6, "content": "撒上香菜，蘸甜辣酱食用"}
                ],
                "description": "海蛎煎是福建传统小吃，外酥里嫩，鲜香可口。海蛎富含锌和蛋白质，有滋阴补肾、益智健脑的功效。",
                "efficacy": ["补肾", "增强免疫力"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "臭鳜鱼",
                "cuisine_type": "徽菜",
                "main_ingredients": ["鳜鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "五花肉"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "糖"],
                "steps": [
                    {"step": 1, "content": "鳜鱼腌制发酵至有特殊气味"},
                    {"step": 2, "content": "鱼身两面煎至金黄"},
                    {"step": 3, "content": "锅中放油，炒香五花肉和葱姜蒜"},
                    {"step": 4, "content": "加入豆瓣酱炒出红油"},
                    {"step": 5, "content": "放入鱼，加生抽、料酒、糖调味"},
                    {"step": 6, "content": "小火焖煮15分钟即可"}
                ],
                "description": "臭鳜鱼是徽菜代表菜，闻着臭吃着香，鱼肉鲜嫩。具有补气养血、健脾开胃的功效。",
                "efficacy": ["补气", "消食"],
                "flavor": "咸鲜微辣",
                "difficulty": "较难",
                "cooking_time": "40分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "毛豆腐",
                "cuisine_type": "徽菜",
                "main_ingredients": ["豆腐"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["辣椒酱", "生抽", "盐"],
                "steps": [
                    {"step": 1, "content": "豆腐发酵至表面长出白色菌丝"},
                    {"step": 2, "content": "平底锅放油，放入毛豆腐煎至两面金黄"},
                    {"step": 3, "content": "调蘸料：辣椒酱、生抽、葱姜蒜末混合"},
                    {"step": 4, "content": "将煎好的毛豆腐切块"},
                    {"step": 5, "content": "蘸料食用即可"},
                    {"step": 6, "content": "也可加调料一起烧制"}
                ],
                "description": "毛豆腐是安徽传统美食，外酥里嫩，风味独特。具有健脾开胃、补充蛋白质的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "锅包肉",
                "cuisine_type": "东北菜",
                "main_ingredients": ["猪里脊肉"],
                "auxiliary_ingredients": ["葱", "姜", "胡萝卜", "香菜"],
                "seasonings": ["醋", "糖", "生抽", "料酒", "淀粉"],
                "steps": [
                    {"step": 1, "content": "里脊肉切大片，用料酒、盐腌制"},
                    {"step": 2, "content": "肉片裹上湿淀粉糊"},
                    {"step": 3, "content": "油温七成热，放入肉片炸至金黄捞出"},
                    {"step": 4, "content": "复炸一次使外皮酥脆"},
                    {"step": 5, "content": "调糖醋汁：醋、糖、生抽煮开"},
                    {"step": 6, "content": "放入肉片快速翻炒，撒葱丝、胡萝卜丝、香菜即可"}
                ],
                "description": "锅包肉是东北传统名菜，外酥里嫩，酸甜可口。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "酸甜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "地三鲜",
                "cuisine_type": "东北菜",
                "main_ingredients": ["土豆", "茄子", "青椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "糖", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "土豆、茄子切滚刀块，青椒切块"},
                    {"step": 2, "content": "土豆和茄子分别过油炸至金黄"},
                    {"step": 3, "content": "调碗汁：生抽、老抽、糖、盐、淀粉、水混合"},
                    {"step": 4, "content": "锅中留油，炒香葱姜蒜"},
                    {"step": 5, "content": "放入土豆、茄子、青椒翻炒"},
                    {"step": 6, "content": "倒入碗汁翻炒均匀即可"}
                ],
                "description": "地三鲜是东北传统菜品，食材简单，味道鲜美。具有健脾开胃、补充维生素的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "25分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "小鸡炖蘑菇",
                "cuisine_type": "东北菜",
                "main_ingredients": ["土鸡", "榛蘑", "粉条"],
                "auxiliary_ingredients": ["葱", "姜", "八角"],
                "seasonings": ["生抽", "老抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "土鸡切块焯水，榛蘑泡发，粉条泡软"},
                    {"step": 2, "content": "锅中放油，炒香鸡块至变色"},
                    {"step": 3, "content": "加入葱姜、八角爆香"},
                    {"step": 4, "content": "加入生抽、老抽、料酒翻炒上色"},
                    {"step": 5, "content": "加入适量水和榛蘑，大火烧开转小火炖1小时"},
                    {"step": 6, "content": "放入粉条继续炖15分钟，加盐调味即可"}
                ],
                "description": "小鸡炖蘑菇是东北传统名菜，鸡肉酥烂，蘑菇鲜香。具有补气养血、增强免疫力的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "90分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "猪肉炖粉条",
                "cuisine_type": "东北菜",
                "main_ingredients": ["五花肉", "粉条", "白菜"],
                "auxiliary_ingredients": ["葱", "姜", "八角"],
                "seasonings": ["生抽", "老抽", "料酒", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "五花肉切块，粉条泡软，白菜切块"},
                    {"step": 2, "content": "锅中放油，煸炒五花肉至出油"},
                    {"step": 3, "content": "加入葱姜、八角爆香"},
                    {"step": 4, "content": "加入生抽、老抽、料酒翻炒上色"},
                    {"step": 5, "content": "加入适量水，大火烧开转小火炖40分钟"},
                    {"step": 6, "content": "放入白菜和粉条继续炖15分钟，加盐调味即可"}
                ],
                "description": "猪肉炖粉条是东北传统菜品，肉香粉滑，汤汁浓郁。具有补气养血、滋阴润燥的功效。",
                "efficacy": ["补血", "滋阴"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "60分钟",
                "calories": "300千卡/100g"
            },
            {
                "name": "番茄炒蛋",
                "cuisine_type": "家常菜",
                "main_ingredients": ["番茄", "鸡蛋"],
                "auxiliary_ingredients": ["葱"],
                "seasonings": ["盐", "糖"],
                "steps": [
                    {"step": 1, "content": "番茄切块，鸡蛋打散加少许盐"},
                    {"step": 2, "content": "锅中放油，倒入蛋液炒至凝固盛出"},
                    {"step": 3, "content": "锅中留油，放入番茄翻炒出汁"},
                    {"step": 4, "content": "加少许糖提鲜"},
                    {"step": 5, "content": "倒入鸡蛋翻炒均匀"},
                    {"step": 6, "content": "加盐调味，撒葱花即可"}
                ],
                "description": "番茄炒蛋是最经典的家常菜，酸甜可口，营养丰富。番茄富含番茄红素，鸡蛋富含蛋白质，有抗氧化、增强免疫力的功效。",
                "efficacy": ["增强免疫力", "美容"],
                "flavor": "酸甜",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "青椒肉丝",
                "cuisine_type": "家常菜",
                "main_ingredients": ["猪里脊肉", "青椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "料酒", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "里脊肉切丝，加料酒、盐、淀粉腌制"},
                    {"step": 2, "content": "青椒切丝"},
                    {"step": 3, "content": "调碗汁：生抽、盐、淀粉、水混合"},
                    {"step": 4, "content": "锅中放油，滑炒肉丝至变色盛出"},
                    {"step": 5, "content": "锅中留油，放入青椒翻炒至断生"},
                    {"step": 6, "content": "倒入肉丝和碗汁翻炒均匀即可"}
                ],
                "description": "青椒肉丝是最常见的家常菜，肉丝嫩滑，青椒爽脆。具有补中益气、增进食欲的功效。",
                "efficacy": ["补气", "消食"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "可乐鸡翅",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鸡翅", "可乐"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "鸡翅两面划刀，便于入味"},
                    {"step": 2, "content": "锅中放油，将鸡翅煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "倒入可乐没过鸡翅"},
                    {"step": 5, "content": "加入生抽、老抽、料酒"},
                    {"step": 6, "content": "大火烧开后转中火炖20分钟，大火收汁即可"}
                ],
                "description": "可乐鸡翅是一道简单易做的家常菜，色泽红亮，甜咸适口，深受年轻人喜爱。鸡翅富含胶原蛋白，有美容养颜的功效。",
                "efficacy": ["美容"],
                "flavor": "甜咸",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "红烧茄子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["茄子"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒"],
                "seasonings": ["生抽", "老抽", "糖", "醋", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "茄子切滚刀块，撒盐腌制10分钟"},
                    {"step": 2, "content": "挤干茄子水分，裹上淀粉"},
                    {"step": 3, "content": "锅中放油，将茄子炸至金黄捞出"},
                    {"step": 4, "content": "调碗汁：生抽、老抽、糖、醋、淀粉、水"},
                    {"step": 5, "content": "锅中留底油，爆香葱姜蒜"},
                    {"step": 6, "content": "放入茄子和青椒，倒入碗汁翻炒均匀"}
                ],
                "description": "红烧茄子是一道经典家常菜，茄子软糯入味，色泽红亮。茄子富含维生素P，有保护心血管、抗衰老的功效。",
                "efficacy": ["清热", "美容"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "80千卡/100g"
            },
            {
                "name": "酸辣土豆丝",
                "cuisine_type": "家常菜",
                "main_ingredients": ["土豆"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "青椒", "红椒"],
                "seasonings": ["醋", "盐", "鸡精"],
                "steps": [
                    {"step": 1, "content": "土豆切丝，用清水浸泡去除淀粉"},
                    {"step": 2, "content": "青红椒切丝，葱姜蒜切末"},
                    {"step": 3, "content": "锅中放油，爆香干辣椒和葱姜蒜"},
                    {"step": 4, "content": "放入土豆丝大火翻炒"},
                    {"step": 5, "content": "加入青红椒丝继续翻炒"},
                    {"step": 6, "content": "加醋、盐、鸡精调味，翻炒均匀即可"}
                ],
                "description": "酸辣土豆丝是一道经典家常菜，口感爽脆，酸辣开胃。土豆富含淀粉和维生素C，有和中养胃、健脾利湿的功效。",
                "efficacy": ["养胃", "消食"],
                "flavor": "酸辣",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "70千卡/100g"
            },
            {
                "name": "干煸四季豆",
                "cuisine_type": "川菜",
                "main_ingredients": ["四季豆", "猪肉末"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "芽菜"],
                "seasonings": ["生抽", "料酒", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "四季豆摘去筋，掰成段"},
                    {"step": 2, "content": "锅中放油，将四季豆炸至表皮起皱捞出"},
                    {"step": 3, "content": "锅中留油，炒香肉末至变色"},
                    {"step": 4, "content": "加入干辣椒、葱姜蒜、芽菜炒香"},
                    {"step": 5, "content": "放入四季豆翻炒"},
                    {"step": 6, "content": "加生抽、盐、糖调味即可"}
                ],
                "description": "干煸四季豆是川菜经典菜品，四季豆干香，肉末酥脆。具有健脾开胃、增进食欲的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "干锅花菜",
                "cuisine_type": "家常菜",
                "main_ingredients": ["花菜", "五花肉"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "青红椒"],
                "seasonings": ["豆瓣酱", "生抽", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "花菜掰成小朵，焯水备用"},
                    {"step": 2, "content": "五花肉切片，青红椒切块"},
                    {"step": 3, "content": "锅中放油，煸炒五花肉至出油"},
                    {"step": 4, "content": "加入豆瓣酱、干辣椒、葱姜蒜爆香"},
                    {"step": 5, "content": "放入花菜大火翻炒"},
                    {"step": 6, "content": "加入青红椒、生抽、盐、糖调味翻炒均匀"}
                ],
                "description": "干锅花菜是一道下饭家常菜，花菜爽脆，五花肉香而不腻。花菜富含维生素C和膳食纤维，有增强免疫力的功效。",
                "efficacy": ["增强免疫力"],
                "flavor": "香辣",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "家常豆腐",
                "cuisine_type": "家常菜",
                "main_ingredients": ["豆腐", "猪肉末"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒", "木耳"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "豆腐切块，用盐水浸泡"},
                    {"step": 2, "content": "锅中放油，将豆腐煎至两面金黄盛出"},
                    {"step": 3, "content": "锅中留油，炒香肉末和豆瓣酱"},
                    {"step": 4, "content": "加入葱姜蒜、木耳、青椒翻炒"},
                    {"step": 5, "content": "放入豆腐，加生抽、料酒、盐调味"},
                    {"step": 6, "content": "加少许水焖煮，勾芡即可"}
                ],
                "description": "家常豆腐是一道经典家常菜，豆腐软嫩入味，咸香适口。豆腐富含优质蛋白质，有清热润燥、生津止渴的功效。",
                "efficacy": ["清热", "养胃"],
                "flavor": "咸鲜微辣",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "冬瓜排骨汤",
                "cuisine_type": "汤",
                "main_ingredients": ["排骨", "冬瓜"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "排骨焯水去血沫，洗净备用"},
                    {"step": 2, "content": "冬瓜去皮切块"},
                    {"step": 3, "content": "将排骨、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开转小火炖1小时"},
                    {"step": 5, "content": "加入冬瓜继续炖20分钟"},
                    {"step": 6, "content": "加盐调味，撒上枸杞和葱花"}
                ],
                "description": "冬瓜排骨汤是一道清淡滋补的汤品，排骨软烂，冬瓜清甜。具有清热解毒、利水消肿的功效，适合夏季食用。",
                "efficacy": ["清热", "消食"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "90分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "玉米排骨汤",
                "cuisine_type": "汤",
                "main_ingredients": ["排骨", "玉米", "胡萝卜"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "排骨焯水去血沫，洗净备用"},
                    {"step": 2, "content": "玉米切段，胡萝卜切块"},
                    {"step": 3, "content": "将排骨、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开转小火炖1小时"},
                    {"step": 5, "content": "加入玉米和胡萝卜继续炖30分钟"},
                    {"step": 6, "content": "加盐调味，撒上葱花即可"}
                ],
                "description": "玉米排骨汤是一道营养丰富的汤品，汤汁鲜甜，排骨软烂。具有补气养血、健脾益胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "100分钟",
                "calories": "140千卡/100g"
            },
            {
                "name": "莲藕排骨汤",
                "cuisine_type": "汤",
                "main_ingredients": ["排骨", "莲藕"],
                "auxiliary_ingredients": ["葱", "姜", "红枣"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "排骨焯水去血沫，洗净备用"},
                    {"step": 2, "content": "莲藕去皮切块，泡水防氧化"},
                    {"step": 3, "content": "将排骨、姜片、红枣放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开转小火炖1小时"},
                    {"step": 5, "content": "加入莲藕继续炖30分钟"},
                    {"step": 6, "content": "加盐调味，撒上葱花即可"}
                ],
                "description": "莲藕排骨汤是一道滋补汤品，莲藕软糯，汤汁鲜甜。具有健脾开胃、养血安神的功效。",
                "efficacy": ["养胃", "安神", "补血"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "100分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "山药排骨汤",
                "cuisine_type": "汤",
                "main_ingredients": ["排骨", "山药"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "排骨焯水去血沫，洗净备用"},
                    {"step": 2, "content": "山药去皮切滚刀块，泡水防氧化"},
                    {"step": 3, "content": "将排骨、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开转小火炖1小时"},
                    {"step": 5, "content": "加入山药继续炖30分钟"},
                    {"step": 6, "content": "加盐调味，撒上枸杞和葱花"}
                ],
                "description": "山药排骨汤是一道滋补汤品，山药软糯，排骨酥烂。具有健脾养胃、补肾益精的功效，适合脾胃虚弱者食用。",
                "efficacy": ["养胃", "补肾", "补气"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "100分钟",
                "calories": "160千卡/100g",
                "suitable_people": ["脾胃虚弱者", "老人", "儿童"]
            },
            {
                "name": "银耳莲子汤",
                "cuisine_type": "甜品",
                "main_ingredients": ["银耳", "莲子", "红枣", "枸杞"],
                "auxiliary_ingredients": ["冰糖"],
                "seasonings": [],
                "steps": [
                    {"step": 1, "content": "银耳提前泡发，撕成小朵"},
                    {"step": 2, "content": "莲子去心，红枣洗净"},
                    {"step": 3, "content": "锅中加适量水，放入银耳大火煮开"},
                    {"step": 4, "content": "转小火炖30分钟至银耳出胶"},
                    {"step": 5, "content": "加入莲子和红枣继续炖20分钟"},
                    {"step": 6, "content": "加入冰糖和枸杞，再煮5分钟即可"}
                ],
                "description": "银耳莲子汤是一道养生甜品，具有滋阴润肺、养心安神的功效。适合秋季食用，可改善皮肤干燥、失眠多梦等症状。",
                "efficacy": ["滋阴", "润肺", "安神", "美容"],
                "flavor": "清甜",
                "difficulty": "简单",
                "cooking_time": "60分钟",
                "calories": "80千卡/100g",
                "suitable_people": ["女性", "老人", "失眠者"]
            },
            {
                "name": "红枣桂圆汤",
                "cuisine_type": "甜品",
                "main_ingredients": ["红枣", "桂圆", "枸杞"],
                "auxiliary_ingredients": ["红糖"],
                "seasonings": [],
                "steps": [
                    {"step": 1, "content": "红枣洗净去核"},
                    {"step": 2, "content": "桂圆去壳取肉"},
                    {"step": 3, "content": "锅中加适量水，放入红枣和桂圆"},
                    {"step": 4, "content": "大火烧开后转小火煮20分钟"},
                    {"step": 5, "content": "加入红糖搅拌至融化"},
                    {"step": 6, "content": "最后加入枸杞煮2分钟即可"}
                ],
                "description": "红枣桂圆汤是一道补血养颜的甜品，适合女性食用。具有补血安神、美容养颜的功效，可改善面色苍白、失眠多梦。",
                "efficacy": ["补血", "安神", "美容"],
                "flavor": "清甜",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "120千卡/100g",
                "suitable_people": ["女性", "贫血者", "失眠者"]
            },
            {
                "name": "枸杞炖鸡汤",
                "cuisine_type": "汤",
                "main_ingredients": ["土鸡", "枸杞", "红枣"],
                "auxiliary_ingredients": ["姜", "葱"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "土鸡切块，焯水去血沫"},
                    {"step": 2, "content": "红枣洗净，姜切片"},
                    {"step": 3, "content": "将鸡块、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开撇去浮沫"},
                    {"step": 5, "content": "转小火炖1.5小时"},
                    {"step": 6, "content": "加入红枣和枸杞，再炖30分钟，加盐调味"}
                ],
                "description": "枸杞炖鸡汤是一道滋补汤品，具有补气养血、滋阴补肾、明目的功效。适合体虚乏力、气血不足者食用。",
                "efficacy": ["补气", "补血", "滋阴", "补肾"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "120分钟",
                "calories": "150千卡/100g",
                "suitable_people": ["体虚者", "老人", "女性"]
            },
            {
                "name": "冰糖雪梨",
                "cuisine_type": "甜品",
                "main_ingredients": ["雪梨", "冰糖"],
                "auxiliary_ingredients": ["枸杞", "银耳"],
                "seasonings": [],
                "steps": [
                    {"step": 1, "content": "雪梨洗净，顶部切开做盖，挖去梨核"},
                    {"step": 2, "content": "梨盅内放入冰糖"},
                    {"step": 3, "content": "盖上梨盖，用牙签固定"},
                    {"step": 4, "content": "放入蒸锅，大火蒸30分钟"},
                    {"step": 5, "content": "取出后加入泡发的银耳和枸杞"},
                    {"step": 6, "content": "继续蒸10分钟即可"}
                ],
                "description": "冰糖雪梨是一道润肺止咳的甜品，适合秋冬季节食用。具有润肺止咳、清热化痰的功效，对咳嗽痰多有很好的缓解作用。",
                "efficacy": ["润肺", "清热", "安神"],
                "flavor": "清甜",
                "difficulty": "简单",
                "cooking_time": "45分钟",
                "calories": "60千卡/100g",
                "suitable_people": ["咳嗽者", "老人", "儿童"]
            },
            {
                "name": "凉拌黄瓜",
                "cuisine_type": "凉菜",
                "main_ingredients": ["黄瓜"],
                "auxiliary_ingredients": ["蒜", "香菜", "辣椒"],
                "seasonings": ["醋", "生抽", "香油", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "黄瓜洗净拍碎，切段"},
                    {"step": 2, "content": "蒜切末，香菜切段，辣椒切圈"},
                    {"step": 3, "content": "将黄瓜放入碗中"},
                    {"step": 4, "content": "加入蒜末、辣椒、香菜"},
                    {"step": 5, "content": "加醋、生抽、香油、盐、糖调味"},
                    {"step": 6, "content": "拌匀即可食用"}
                ],
                "description": "凉拌黄瓜是一道清爽开胃的凉菜，黄瓜脆嫩，酸辣爽口。黄瓜富含水分和维生素，有清热解毒、利尿消肿的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "酸辣爽口",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "30千卡/100g"
            },
            {
                "name": "凉拌木耳",
                "cuisine_type": "凉菜",
                "main_ingredients": ["黑木耳"],
                "auxiliary_ingredients": ["蒜", "香菜", "辣椒", "胡萝卜"],
                "seasonings": ["醋", "生抽", "香油", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "木耳提前泡发，焯水后过凉水"},
                    {"step": 2, "content": "胡萝卜切丝焯水"},
                    {"step": 3, "content": "蒜切末，香菜切段，辣椒切圈"},
                    {"step": 4, "content": "将木耳和胡萝卜放入碗中"},
                    {"step": 5, "content": "加入蒜末、辣椒、香菜"},
                    {"step": 6, "content": "加醋、生抽、香油、盐、糖拌匀即可"}
                ],
                "description": "凉拌木耳是一道清爽开胃的凉菜，木耳爽脆，营养丰富。木耳富含铁和膳食纤维，有补血养颜、清肠排毒的功效。",
                "efficacy": ["补血", "美容"],
                "flavor": "酸辣爽口",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "40千卡/100g"
            },
            {
                "name": "皮蛋豆腐",
                "cuisine_type": "凉菜",
                "main_ingredients": ["嫩豆腐", "皮蛋"],
                "auxiliary_ingredients": ["葱", "蒜", "香菜"],
                "seasonings": ["生抽", "香油", "辣椒油", "盐"],
                "steps": [
                    {"step": 1, "content": "嫩豆腐切块，码入盘中"},
                    {"step": 2, "content": "皮蛋去壳切丁，铺在豆腐上"},
                    {"step": 3, "content": "葱切花，蒜切末，香菜切段"},
                    {"step": 4, "content": "将葱花、蒜末、香菜撒在皮蛋上"},
                    {"step": 5, "content": "淋上生抽和香油"},
                    {"step": 6, "content": "根据口味加辣椒油即可"}
                ],
                "description": "皮蛋豆腐是一道清爽开胃的凉菜，豆腐嫩滑，皮蛋香醇。豆腐富含蛋白质，皮蛋富含铁，有补铁补血、清热润燥的功效。",
                "efficacy": ["补血", "清热"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "蛋炒饭",
                "cuisine_type": "主食",
                "main_ingredients": ["米饭", "鸡蛋"],
                "auxiliary_ingredients": ["葱", "火腿", "胡萝卜", "青豆"],
                "seasonings": ["盐", "生抽"],
                "steps": [
                    {"step": 1, "content": "米饭最好是隔夜饭，打散备用"},
                    {"step": 2, "content": "鸡蛋打散，火腿、胡萝卜切丁"},
                    {"step": 3, "content": "锅中放油，倒入蛋液炒散盛出"},
                    {"step": 4, "content": "锅中放油，放入火腿、胡萝卜、青豆翻炒"},
                    {"step": 5, "content": "放入米饭大火翻炒至粒粒分明"},
                    {"step": 6, "content": "加入鸡蛋、盐、生抽调味，撒葱花即可"}
                ],
                "description": "蛋炒饭是最经典的快手主食，米饭粒粒分明，鸡蛋香嫩。具有补充能量、提供蛋白质的功效。",
                "efficacy": ["补气"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "葱油拌面",
                "cuisine_type": "主食",
                "main_ingredients": ["面条", "小葱"],
                "auxiliary_ingredients": [],
                "seasonings": ["生抽", "老抽", "糖", "油"],
                "steps": [
                    {"step": 1, "content": "小葱切段，葱白和葱绿分开"},
                    {"step": 2, "content": "调碗汁：生抽、老抽、糖混合"},
                    {"step": 3, "content": "锅中放油，小火炸葱段至金黄酥脆"},
                    {"step": 4, "content": "面条煮熟，捞入碗中"},
                    {"step": 5, "content": "倒入碗汁和葱油"},
                    {"step": 6, "content": "撒上炸好的葱段拌匀即可"}
                ],
                "description": "葱油拌面是上海传统面食，面条劲道，葱香浓郁。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜葱香",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "红烧牛肉面",
                "cuisine_type": "主食",
                "main_ingredients": ["牛肉", "面条"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮", "香菜"],
                "seasonings": ["生抽", "老抽", "料酒", "豆瓣酱", "盐"],
                "steps": [
                    {"step": 1, "content": "牛肉切块焯水，洗净备用"},
                    {"step": 2, "content": "锅中放油，炒香豆瓣酱和葱姜"},
                    {"step": 3, "content": "放入牛肉翻炒上色"},
                    {"step": 4, "content": "加生抽、老抽、料酒、八角、桂皮和水"},
                    {"step": 5, "content": "大火烧开转小火炖2小时"},
                    {"step": 6, "content": "面条煮熟，浇上牛肉汤和牛肉，撒香菜即可"}
                ],
                "description": "红烧牛肉面是一道经典面食，牛肉软烂，汤汁浓郁。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "酸辣汤",
                "cuisine_type": "汤",
                "main_ingredients": ["豆腐", "木耳", "鸡蛋"],
                "auxiliary_ingredients": ["葱", "姜", "香菜"],
                "seasonings": ["醋", "胡椒粉", "生抽", "淀粉", "香油"],
                "steps": [
                    {"step": 1, "content": "豆腐、木耳切丝，鸡蛋打散"},
                    {"step": 2, "content": "锅中放水烧开，放入豆腐丝和木耳丝"},
                    {"step": 3, "content": "加生抽调味"},
                    {"step": 4, "content": "用水淀粉勾芡"},
                    {"step": 5, "content": "淋入蛋液，加醋和胡椒粉"},
                    {"step": 6, "content": "淋香油，撒香菜即可"}
                ],
                "description": "酸辣汤是一道开胃汤品，酸辣爽口，暖胃驱寒。具有开胃消食、驱寒暖身的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "酸辣",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "50千卡/100g"
            },
            {
                "name": "紫菜蛋花汤",
                "cuisine_type": "汤",
                "main_ingredients": ["紫菜", "鸡蛋"],
                "auxiliary_ingredients": ["葱", "虾皮"],
                "seasonings": ["盐", "香油"],
                "steps": [
                    {"step": 1, "content": "紫菜撕碎，鸡蛋打散"},
                    {"step": 2, "content": "锅中加水烧开，放入紫菜和虾皮"},
                    {"step": 3, "content": "煮2分钟后淋入蛋液"},
                    {"step": 4, "content": "用筷子轻轻搅动形成蛋花"},
                    {"step": 5, "content": "加盐调味"},
                    {"step": 6, "content": "淋香油，撒葱花即可"}
                ],
                "description": "紫菜蛋花汤是一道简单快手的汤品，紫菜鲜美，蛋花嫩滑。紫菜富含碘和矿物质，有补碘、预防甲状腺疾病的功效。",
                "efficacy": ["增强免疫力"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "30千卡/100g"
            },
            {
                "name": "番茄蛋汤",
                "cuisine_type": "汤",
                "main_ingredients": ["番茄", "鸡蛋"],
                "auxiliary_ingredients": ["葱"],
                "seasonings": ["盐", "香油"],
                "steps": [
                    {"step": 1, "content": "番茄切块，鸡蛋打散"},
                    {"step": 2, "content": "锅中放油，炒香番茄至出汁"},
                    {"step": 3, "content": "加入适量水烧开"},
                    {"step": 4, "content": "淋入蛋液，用筷子搅动形成蛋花"},
                    {"step": 5, "content": "加盐调味"},
                    {"step": 6, "content": "淋香油，撒葱花即可"}
                ],
                "description": "番茄蛋汤是一道经典家常汤品，酸甜开胃，营养丰富。番茄富含番茄红素和维生素C，有抗氧化、增强免疫力的功效。",
                "efficacy": ["增强免疫力", "美容"],
                "flavor": "酸甜",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "40千卡/100g"
            },
            {
                "name": "啤酒鸭",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鸭子", "啤酒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮", "干辣椒"],
                "seasonings": ["生抽", "老抽", "料酒", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "鸭子切块焯水，洗净备用"},
                    {"step": 2, "content": "锅中放油，煸炒鸭肉至出油"},
                    {"step": 3, "content": "加入葱姜蒜、八角、桂皮、干辣椒爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒翻炒上色"},
                    {"step": 5, "content": "倒入啤酒没过鸭肉，大火烧开转小火炖1小时"},
                    {"step": 6, "content": "大火收汁，加盐、糖调味即可"}
                ],
                "description": "啤酒鸭是一道经典家常菜，鸭肉软烂，酒香浓郁。具有滋阴养胃、利水消肿的功效。",
                "efficacy": ["滋阴", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "90分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "红烧鸡翅",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鸡翅"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "鸡翅两面划刀，焯水去血沫"},
                    {"step": 2, "content": "锅中放油，将鸡翅煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、冰糖翻炒上色"},
                    {"step": 5, "content": "加适量水，大火烧开转小火炖20分钟"},
                    {"step": 6, "content": "大火收汁即可"}
                ],
                "description": "红烧鸡翅是一道经典家常菜，鸡翅软烂入味，色泽红亮。鸡翅富含胶原蛋白，有美容养颜的功效。",
                "efficacy": ["美容"],
                "flavor": "咸鲜微甜",
                "difficulty": "简单",
                "cooking_time": "35分钟",
                "calories": "240千卡/100g"
            },
            {
                "name": "孜然羊肉",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["羊肉", "洋葱", "香菜"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["孜然粉", "辣椒粉", "生抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "羊肉切片，用料酒、生抽腌制"},
                    {"step": 2, "content": "洋葱切丝，香菜切段"},
                    {"step": 3, "content": "锅中放油，大火爆炒羊肉至变色盛出"},
                    {"step": 4, "content": "锅中留油，炒香洋葱"},
                    {"step": 5, "content": "倒入羊肉，撒孜然粉、辣椒粉、盐翻炒"},
                    {"step": 6, "content": "撒上香菜即可"}
                ],
                "description": "孜然羊肉是新疆传统菜品，羊肉鲜嫩，孜然香浓。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "250千卡/100g"
            },
            {
                "name": "葱爆羊肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["羊肉", "大葱"],
                "auxiliary_ingredients": ["姜", "蒜"],
                "seasonings": ["生抽", "料酒", "醋", "盐"],
                "steps": [
                    {"step": 1, "content": "羊肉切片，用料酒、生抽腌制"},
                    {"step": 2, "content": "大葱切斜段"},
                    {"step": 3, "content": "锅中放油，大火爆炒羊肉至变色盛出"},
                    {"step": 4, "content": "锅中留油，放入大葱翻炒至断生"},
                    {"step": 5, "content": "倒入羊肉，加生抽、醋、盐调味"},
                    {"step": 6, "content": "大火翻炒均匀即可"}
                ],
                "description": "葱爆羊肉是一道经典家常菜，羊肉嫩滑，葱香浓郁。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "咸鲜葱香",
                "difficulty": "普通",
                "cooking_time": "15分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "清蒸鱼",
                "cuisine_type": "粤菜",
                "main_ingredients": ["鲈鱼"],
                "auxiliary_ingredients": ["葱", "姜", "红椒"],
                "seasonings": ["蒸鱼豉油", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "鲈鱼处理干净，两面划几刀"},
                    {"step": 2, "content": "鱼身抹盐和料酒，腌制10分钟"},
                    {"step": 3, "content": "鱼身铺上葱姜丝"},
                    {"step": 4, "content": "水开后放入鱼，大火蒸8-10分钟"},
                    {"step": 5, "content": "倒掉蒸出的水，去掉葱姜"},
                    {"step": 6, "content": "铺上新的葱丝红椒丝，淋上热油和蒸鱼豉油"}
                ],
                "description": "清蒸鲈鱼是粤菜经典做法，鱼肉鲜嫩，原汁原味。鲈鱼富含蛋白质和DHA，有健脑益智、健脾益气的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "红烧鱼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鲤鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "醋", "糖", "盐"],
                "steps": [
                    {"step": 1, "content": "鲤鱼处理干净，两面划花刀，用料酒、盐腌制"},
                    {"step": 2, "content": "锅中放油，将鱼煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、醋、糖和适量水"},
                    {"step": 5, "content": "大火烧开转小火炖15分钟"},
                    {"step": 6, "content": "大火收汁即可"}
                ],
                "description": "红烧鱼是一道经典家常菜，鱼肉鲜嫩，汤汁浓郁。具有健脾开胃、利水消肿的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "糖醋鱼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["草鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["醋", "糖", "番茄酱", "生抽", "淀粉"],
                "steps": [
                    {"step": 1, "content": "草鱼处理干净，两面划花刀，用料酒、盐腌制"},
                    {"step": 2, "content": "鱼身拍满淀粉"},
                    {"step": 3, "content": "油温七成热，将鱼炸至金黄定型捞出"},
                    {"step": 4, "content": "调糖醋汁：醋、糖、番茄酱、生抽、水煮开"},
                    {"step": 5, "content": "勾芡后浇在鱼上"},
                    {"step": 6, "content": "撒上葱花即可"}
                ],
                "description": "糖醋鱼是一道经典家常菜，外酥里嫩，酸甜可口。具有健脾开胃、增进食欲的功效。",
                "efficacy": ["消食"],
                "flavor": "酸甜",
                "difficulty": "较难",
                "cooking_time": "35分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "干锅土豆片",
                "cuisine_type": "家常菜",
                "main_ingredients": ["土豆", "五花肉"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "青红椒"],
                "seasonings": ["豆瓣酱", "生抽", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "土豆切片，用清水浸泡去除淀粉"},
                    {"step": 2, "content": "五花肉切片，青红椒切块"},
                    {"step": 3, "content": "锅中放油，将土豆片煎至两面金黄盛出"},
                    {"step": 4, "content": "锅中留油，煸炒五花肉至出油"},
                    {"step": 5, "content": "加入豆瓣酱、干辣椒、葱姜蒜爆香"},
                    {"step": 6, "content": "放入土豆片和青红椒，加生抽、盐、糖调味翻炒"}
                ],
                "description": "干锅土豆片是一道下饭家常菜，土豆软糯，香辣可口。具有健脾开胃、补充能量的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "香辣",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "蒜蓉生菜",
                "cuisine_type": "家常菜",
                "main_ingredients": ["生菜"],
                "auxiliary_ingredients": ["蒜"],
                "seasonings": ["生抽", "蚝油", "盐", "油"],
                "steps": [
                    {"step": 1, "content": "生菜洗净，蒜切末"},
                    {"step": 2, "content": "锅中烧水，加少许盐和油，放入生菜焯水30秒"},
                    {"step": 3, "content": "捞出沥干，码入盘中"},
                    {"step": 4, "content": "锅中放油，炒香蒜末"},
                    {"step": 5, "content": "加生抽、蚝油、少许水煮开"},
                    {"step": 6, "content": "淋在生菜上即可"}
                ],
                "description": "蒜蓉生菜是一道清爽家常菜，生菜脆嫩，蒜香浓郁。生菜富含维生素和膳食纤维，有清热解毒、促进消化的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "咸鲜蒜香",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "40千卡/100g"
            },
            {
                "name": "蚝油生菜",
                "cuisine_type": "粤菜",
                "main_ingredients": ["生菜"],
                "auxiliary_ingredients": ["蒜"],
                "seasonings": ["蚝油", "生抽", "糖", "淀粉"],
                "steps": [
                    {"step": 1, "content": "生菜洗净，蒜切末"},
                    {"step": 2, "content": "锅中烧水，加少许盐和油，放入生菜焯水30秒"},
                    {"step": 3, "content": "捞出沥干，码入盘中"},
                    {"step": 4, "content": "锅中放油，炒香蒜末"},
                    {"step": 5, "content": "加蚝油、生抽、糖、水煮开，勾芡"},
                    {"step": 6, "content": "淋在生菜上即可"}
                ],
                "description": "蚝油生菜是一道粤式家常菜，生菜脆嫩，蚝油鲜香。生菜富含维生素和膳食纤维，有清热解毒、促进消化的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "45千卡/100g"
            },
            {
                "name": "清炒西兰花",
                "cuisine_type": "家常菜",
                "main_ingredients": ["西兰花"],
                "auxiliary_ingredients": ["蒜", "胡萝卜"],
                "seasonings": ["盐", "生抽"],
                "steps": [
                    {"step": 1, "content": "西兰花掰成小朵，胡萝卜切片"},
                    {"step": 2, "content": "锅中烧水，加少许盐和油，放入西兰花焯水1分钟"},
                    {"step": 3, "content": "捞出过凉水，沥干备用"},
                    {"step": 4, "content": "锅中放油，炒香蒜末"},
                    {"step": 5, "content": "放入西兰花和胡萝卜翻炒"},
                    {"step": 6, "content": "加盐、生抽调味即可"}
                ],
                "description": "清炒西兰花是一道健康家常菜，西兰花脆嫩，清淡爽口。西兰花富含维生素C和抗氧化物质，有增强免疫力、抗衰老的功效。",
                "efficacy": ["增强免疫力", "美容"],
                "flavor": "清淡",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "35千卡/100g"
            },
            {
                "name": "炒青菜",
                "cuisine_type": "家常菜",
                "main_ingredients": ["青菜"],
                "auxiliary_ingredients": ["蒜"],
                "seasonings": ["盐", "油"],
                "steps": [
                    {"step": 1, "content": "青菜洗净，蒜切末"},
                    {"step": 2, "content": "锅中放油，炒香蒜末"},
                    {"step": 3, "content": "放入青菜大火翻炒"},
                    {"step": 4, "content": "炒至青菜变软"},
                    {"step": 5, "content": "加盐调味"},
                    {"step": 6, "content": "翻炒均匀即可"}
                ],
                "description": "炒青菜是最简单的家常菜，青菜脆嫩，清淡爽口。青菜富含维生素和膳食纤维，有清热解毒、促进消化的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "清淡",
                "difficulty": "简单",
                "cooking_time": "5分钟",
                "calories": "25千卡/100g"
            },
            {
                "name": "红烧豆腐",
                "cuisine_type": "家常菜",
                "main_ingredients": ["豆腐"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒"],
                "seasonings": ["生抽", "老抽", "糖", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "豆腐切块，用盐水浸泡"},
                    {"step": 2, "content": "锅中放油，将豆腐煎至两面金黄盛出"},
                    {"step": 3, "content": "锅中留油，炒香葱姜蒜"},
                    {"step": 4, "content": "加生抽、老抽、糖和适量水"},
                    {"step": 5, "content": "放入豆腐焖煮5分钟"},
                    {"step": 6, "content": "加青椒块，勾芡收汁即可"}
                ],
                "description": "红烧豆腐是一道经典家常菜，豆腐软嫩入味，色泽红亮。豆腐富含优质蛋白质，有清热润燥、生津止渴的功效。",
                "efficacy": ["清热", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "90千卡/100g"
            },
            {
                "name": "酿豆腐",
                "cuisine_type": "客家菜",
                "main_ingredients": ["豆腐", "猪肉末"],
                "auxiliary_ingredients": ["葱", "姜", "香菇"],
                "seasonings": ["生抽", "料酒", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "豆腐切块，中间挖洞"},
                    {"step": 2, "content": "猪肉末加葱姜末、香菇末、调料拌匀成馅"},
                    {"step": 3, "content": "将肉馅酿入豆腐中"},
                    {"step": 4, "content": "锅中放油，将酿豆腐煎至两面金黄"},
                    {"step": 5, "content": "加适量水、生抽，焖煮10分钟"},
                    {"step": 6, "content": "勾芡收汁即可"}
                ],
                "description": "酿豆腐是客家传统名菜，豆腐软嫩，肉馅鲜美。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "土豆烧牛肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["牛肉", "土豆"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮"],
                "seasonings": ["生抽", "老抽", "料酒", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "牛肉切块焯水，洗净备用"},
                    {"step": 2, "content": "土豆去皮切块"},
                    {"step": 3, "content": "锅中放油，炒香牛肉和葱姜"},
                    {"step": 4, "content": "加生抽、老抽、料酒、八角、桂皮和水"},
                    {"step": 5, "content": "大火烧开转小火炖1小时"},
                    {"step": 6, "content": "放入土豆继续炖30分钟，加盐、糖调味即可"}
                ],
                "description": "土豆烧牛肉是一道经典家常菜，牛肉软烂，土豆绵软。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "100分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "红烧牛肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["牛肉"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮", "香叶"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "牛肉切块焯水，洗净备用"},
                    {"step": 2, "content": "锅中放油，炒化冰糖至糖色"},
                    {"step": 3, "content": "放入牛肉翻炒上色"},
                    {"step": 4, "content": "加葱姜、八角、桂皮、香叶爆香"},
                    {"step": 5, "content": "加生抽、老抽、料酒和适量水"},
                    {"step": 6, "content": "大火烧开转小火炖2小时，加盐调味即可"}
                ],
                "description": "红烧牛肉是一道经典家常菜，牛肉软烂入味，色泽红亮。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜微甜",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "160千卡/100g"
            },
            {
                "name": "老鸭汤",
                "cuisine_type": "汤",
                "main_ingredients": ["老鸭", "酸萝卜"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "老鸭处理干净，切块焯水"},
                    {"step": 2, "content": "酸萝卜切块"},
                    {"step": 3, "content": "将鸭块、酸萝卜、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开撇去浮沫"},
                    {"step": 5, "content": "转小火炖2小时"},
                    {"step": 6, "content": "加盐调味，撒上枸杞即可"}
                ],
                "description": "老鸭汤是一道滋补汤品，鸭肉软烂，汤汁鲜美。具有滋阴养胃、利水消肿的功效。",
                "efficacy": ["滋阴", "养胃"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "海带排骨汤",
                "cuisine_type": "汤",
                "main_ingredients": ["排骨", "海带"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "排骨焯水去血沫，洗净备用"},
                    {"step": 2, "content": "海带泡发切块"},
                    {"step": 3, "content": "将排骨、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开转小火炖1小时"},
                    {"step": 5, "content": "加入海带继续炖30分钟"},
                    {"step": 6, "content": "加盐调味，撒上枸杞和葱花"}
                ],
                "description": "海带排骨汤是一道营养汤品，排骨软烂，海带软糯。具有补碘、补钙、软坚散结的功效。",
                "efficacy": ["增强免疫力"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "100分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "绿豆汤",
                "cuisine_type": "甜品",
                "main_ingredients": ["绿豆"],
                "auxiliary_ingredients": [],
                "seasonings": ["冰糖"],
                "steps": [
                    {"step": 1, "content": "绿豆提前浸泡2小时"},
                    {"step": 2, "content": "锅中加适量水，放入绿豆"},
                    {"step": 3, "content": "大火烧开后转小火煮40分钟"},
                    {"step": 4, "content": "煮至绿豆开花"},
                    {"step": 5, "content": "加入冰糖搅拌至融化"},
                    {"step": 6, "content": "晾凉后食用更佳"}
                ],
                "description": "绿豆汤是夏季消暑佳品，清热解毒，消暑止渴。具有清热解毒、消暑利尿的功效，适合夏季食用。",
                "efficacy": ["清热", "消食"],
                "flavor": "清甜",
                "difficulty": "简单",
                "cooking_time": "50分钟",
                "calories": "60千卡/100g",
                "suitable_people": ["上火者", "夏季"]
            },
            {
                "name": "红豆薏米粥",
                "cuisine_type": "粥",
                "main_ingredients": ["红豆", "薏米", "大米"],
                "auxiliary_ingredients": [],
                "seasonings": ["冰糖"],
                "steps": [
                    {"step": 1, "content": "红豆、薏米提前浸泡4小时"},
                    {"step": 2, "content": "大米洗净"},
                    {"step": 3, "content": "将红豆、薏米、大米放入锅中"},
                    {"step": 4, "content": "加适量水，大火烧开"},
                    {"step": 5, "content": "转小火煮1小时至软烂"},
                    {"step": 6, "content": "加冰糖调味即可"}
                ],
                "description": "红豆薏米粥是一道养生粥品，具有祛湿健脾、利水消肿的功效。适合湿气重、水肿者食用。",
                "efficacy": ["养胃", "消食"],
                "flavor": "清甜",
                "difficulty": "简单",
                "cooking_time": "80分钟",
                "calories": "80千卡/100g",
                "suitable_people": ["湿气重者", "水肿者"]
            },
            {
                "name": "拍黄瓜",
                "cuisine_type": "凉菜",
                "main_ingredients": ["黄瓜"],
                "auxiliary_ingredients": ["蒜", "辣椒"],
                "seasonings": ["醋", "生抽", "香油", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "黄瓜洗净，用刀拍碎"},
                    {"step": 2, "content": "切成小段"},
                    {"step": 3, "content": "蒜切末，辣椒切圈"},
                    {"step": 4, "content": "将黄瓜放入碗中"},
                    {"step": 5, "content": "加入蒜末、辣椒"},
                    {"step": 6, "content": "加醋、生抽、香油、盐、糖拌匀即可"}
                ],
                "description": "拍黄瓜是一道清爽开胃的凉菜，黄瓜脆嫩，酸辣爽口。黄瓜富含水分和维生素，有清热解毒、利尿消肿的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "酸辣爽口",
                "difficulty": "简单",
                "cooking_time": "5分钟",
                "calories": "30千卡/100g"
            },
            {
                "name": "凉拌三丝",
                "cuisine_type": "凉菜",
                "main_ingredients": ["黄瓜", "胡萝卜", "豆腐皮"],
                "auxiliary_ingredients": ["蒜", "香菜"],
                "seasonings": ["醋", "生抽", "香油", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "黄瓜、胡萝卜切丝，豆腐皮切丝焯水"},
                    {"step": 2, "content": "蒜切末，香菜切段"},
                    {"step": 3, "content": "将三丝放入碗中"},
                    {"step": 4, "content": "加入蒜末、香菜"},
                    {"step": 5, "content": "加醋、生抽、香油、盐、糖调味"},
                    {"step": 6, "content": "拌匀即可食用"}
                ],
                "description": "凉拌三丝是一道清爽开胃的凉菜，口感丰富，酸辣爽口。具有清热解毒、开胃消食的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "酸辣爽口",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "50千卡/100g"
            },
            {
                "name": "凉拌海带丝",
                "cuisine_type": "凉菜",
                "main_ingredients": ["海带丝"],
                "auxiliary_ingredients": ["蒜", "辣椒", "香菜"],
                "seasonings": ["醋", "生抽", "香油", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "海带丝提前泡发，焯水后过凉水"},
                    {"step": 2, "content": "蒜切末，辣椒切圈，香菜切段"},
                    {"step": 3, "content": "将海带丝放入碗中"},
                    {"step": 4, "content": "加入蒜末、辣椒、香菜"},
                    {"step": 5, "content": "加醋、生抽、香油、盐、糖调味"},
                    {"step": 6, "content": "拌匀即可食用"}
                ],
                "description": "凉拌海带丝是一道清爽开胃的凉菜，海带爽脆，酸辣可口。海带富含碘和膳食纤维，有补碘、清肠排毒的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "酸辣爽口",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "35千卡/100g"
            },
            {
                "name": "鱼头豆腐汤",
                "cuisine_type": "汤",
                "main_ingredients": ["鱼头", "豆腐"],
                "auxiliary_ingredients": ["葱", "姜", "香菜"],
                "seasonings": ["料酒", "盐", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "鱼头洗净对半切开，用料酒、盐腌制"},
                    {"step": 2, "content": "豆腐切块，焯水备用"},
                    {"step": 3, "content": "锅中放油，将鱼头煎至两面金黄"},
                    {"step": 4, "content": "加入开水和姜片，大火煮10分钟"},
                    {"step": 5, "content": "放入豆腐继续煮10分钟"},
                    {"step": 6, "content": "加盐、胡椒粉调味，撒香菜即可"}
                ],
                "description": "鱼头豆腐汤是一道营养丰富的汤品，汤色奶白，鱼肉鲜嫩。具有健脑益智、补充蛋白质的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "萝卜牛腩",
                "cuisine_type": "粤菜",
                "main_ingredients": ["牛腩", "白萝卜"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮", "香叶"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "牛腩切块焯水，洗净备用"},
                    {"step": 2, "content": "白萝卜去皮切块"},
                    {"step": 3, "content": "锅中放油，炒香牛腩和葱姜"},
                    {"step": 4, "content": "加生抽、老抽、料酒、冰糖和香料"},
                    {"step": 5, "content": "加水炖煮2小时至牛腩软烂"},
                    {"step": 6, "content": "放入萝卜继续炖30分钟，加盐调味即可"}
                ],
                "description": "萝卜牛腩是广东传统菜品，牛腩软烂，萝卜入味。具有补中益气、健脾开胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "180分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "牛腩煲",
                "cuisine_type": "粤菜",
                "main_ingredients": ["牛腩", "腐竹", "萝卜"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮"],
                "seasonings": ["柱侯酱", "生抽", "老抽", "料酒", "冰糖"],
                "steps": [
                    {"step": 1, "content": "牛腩切块焯水，洗净备用"},
                    {"step": 2, "content": "腐竹提前泡发，萝卜切块"},
                    {"step": 3, "content": "砂锅放油，炒香柱侯酱和葱姜蒜"},
                    {"step": 4, "content": "放入牛腩翻炒上色"},
                    {"step": 5, "content": "加生抽、老抽、料酒、冰糖和香料，加水炖2小时"},
                    {"step": 6, "content": "放入腐竹和萝卜继续炖30分钟即可"}
                ],
                "description": "牛腩煲是广东经典煲仔菜，牛腩软烂入味，腐竹吸满汤汁。具有补中益气、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "180分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "白萝卜炖排骨",
                "cuisine_type": "汤",
                "main_ingredients": ["排骨", "白萝卜"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞"],
                "seasonings": ["盐", "料酒"],
                "steps": [
                    {"step": 1, "content": "排骨焯水去血沫，洗净备用"},
                    {"step": 2, "content": "白萝卜去皮切块"},
                    {"step": 3, "content": "将排骨、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开转小火炖1小时"},
                    {"step": 5, "content": "加入萝卜继续炖30分钟"},
                    {"step": 6, "content": "加盐调味，撒上枸杞即可"}
                ],
                "description": "白萝卜炖排骨是一道家常滋补汤品，汤汁清甜，排骨软烂。具有清热化痰、消食健胃的功效。",
                "efficacy": ["清热", "消食", "养胃"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "100分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "红烧牛腩",
                "cuisine_type": "家常菜",
                "main_ingredients": ["牛腩"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮", "香叶"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "牛腩切块焯水，洗净备用"},
                    {"step": 2, "content": "锅中放油，炒化冰糖至糖色"},
                    {"step": 3, "content": "放入牛腩翻炒上色"},
                    {"step": 4, "content": "加入葱姜蒜和香料爆香"},
                    {"step": 5, "content": "加生抽、老抽、料酒和适量水"},
                    {"step": 6, "content": "大火烧开转小火炖2小时，加盐调味即可"}
                ],
                "description": "红烧牛腩是一道经典家常菜，牛腩软烂入味，色泽红亮。具有补中益气、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜微甜",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "番茄牛腩",
                "cuisine_type": "家常菜",
                "main_ingredients": ["牛腩", "番茄"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "土豆", "胡萝卜"],
                "seasonings": ["番茄酱", "生抽", "料酒", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "牛腩切块焯水，洗净备用"},
                    {"step": 2, "content": "番茄切块，土豆、胡萝卜切块"},
                    {"step": 3, "content": "锅中放油，炒香牛腩和葱姜"},
                    {"step": 4, "content": "加入番茄和番茄酱炒出汁"},
                    {"step": 5, "content": "加生抽、料酒和适量水炖1.5小时"},
                    {"step": 6, "content": "放入土豆、胡萝卜继续炖30分钟，加盐调味即可"}
                ],
                "description": "番茄牛腩是一道酸甜可口的家常菜，牛腩软烂，汤汁浓郁。具有补中益气、开胃消食的功效。",
                "efficacy": ["补气", "消食"],
                "flavor": "酸甜",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "咖喱牛肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["牛肉", "土豆", "胡萝卜", "洋葱"],
                "auxiliary_ingredients": ["姜", "蒜"],
                "seasonings": ["咖喱块", "椰浆", "盐"],
                "steps": [
                    {"step": 1, "content": "牛肉切块焯水，洗净备用"},
                    {"step": 2, "content": "土豆、胡萝卜、洋葱切块"},
                    {"step": 3, "content": "锅中放油，炒香牛肉和姜蒜"},
                    {"step": 4, "content": "加入洋葱炒香，放入土豆和胡萝卜"},
                    {"step": 5, "content": "加水炖煮1小时至牛肉软烂"},
                    {"step": 6, "content": "加入咖喱块和椰浆，煮至汤汁浓稠即可"}
                ],
                "description": "咖喱牛肉是一道异域风味的家常菜，牛肉软烂，咖喱香浓。具有补中益气、增进食欲的功效。",
                "efficacy": ["补气", "消食"],
                "flavor": "咖喱香浓",
                "difficulty": "普通",
                "cooking_time": "90分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "咖喱鸡肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鸡肉", "土豆", "胡萝卜", "洋葱"],
                "auxiliary_ingredients": ["姜", "蒜"],
                "seasonings": ["咖喱块", "椰浆", "盐"],
                "steps": [
                    {"step": 1, "content": "鸡肉切块，土豆、胡萝卜、洋葱切块"},
                    {"step": 2, "content": "锅中放油，炒香鸡肉至变色"},
                    {"step": 3, "content": "加入洋葱炒香"},
                    {"step": 4, "content": "放入土豆和胡萝卜翻炒"},
                    {"step": 5, "content": "加水煮20分钟"},
                    {"step": 6, "content": "加入咖喱块和椰浆，煮至汤汁浓稠即可"}
                ],
                "description": "咖喱鸡肉是一道简单快手的家常菜，鸡肉嫩滑，咖喱香浓。具有温中益气、增进食欲的功效。",
                "efficacy": ["补气", "消食"],
                "flavor": "咖喱香浓",
                "difficulty": "简单",
                "cooking_time": "40分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "咖喱土豆",
                "cuisine_type": "家常菜",
                "main_ingredients": ["土豆", "胡萝卜", "洋葱"],
                "auxiliary_ingredients": ["蒜"],
                "seasonings": ["咖喱块", "椰浆", "盐"],
                "steps": [
                    {"step": 1, "content": "土豆、胡萝卜切块，洋葱切块"},
                    {"step": 2, "content": "锅中放油，炒香洋葱和蒜"},
                    {"step": 3, "content": "放入土豆和胡萝卜翻炒"},
                    {"step": 4, "content": "加水煮15分钟至蔬菜软烂"},
                    {"step": 5, "content": "加入咖喱块搅拌至融化"},
                    {"step": 6, "content": "加入椰浆，煮至汤汁浓稠即可"}
                ],
                "description": "咖喱土豆是一道素食家常菜，土豆软糯，咖喱香浓。具有健脾开胃、补充能量的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "咖喱香浓",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "宫保虾球",
                "cuisine_type": "川菜",
                "main_ingredients": ["虾仁", "花生米", "干辣椒", "花椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["醋", "糖", "生抽", "料酒", "淀粉"],
                "steps": [
                    {"step": 1, "content": "虾仁加料酒、盐、淀粉腌制"},
                    {"step": 2, "content": "调宫保汁：醋、糖、生抽、淀粉、水混合"},
                    {"step": 3, "content": "花生米炸至酥脆备用"},
                    {"step": 4, "content": "锅中放油，爆香花椒和干辣椒"},
                    {"step": 5, "content": "放入虾仁滑炒至变色，加入葱姜蒜"},
                    {"step": 6, "content": "倒入宫保汁翻炒，最后加入花生米即可"}
                ],
                "description": "宫保虾球是川菜经典菜品，虾仁鲜嫩，花生酥脆，酸甜微辣。具有补肾壮阳、增强免疫力的功效。",
                "efficacy": ["补肾", "增强免疫力"],
                "flavor": "酸甜微辣",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "油焖大虾",
                "cuisine_type": "鲁菜",
                "main_ingredients": ["大虾"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["番茄酱", "生抽", "料酒", "糖", "盐"],
                "steps": [
                    {"step": 1, "content": "大虾剪去须脚，开背去虾线"},
                    {"step": 2, "content": "锅中放油，将虾煎至两面变红"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "加入番茄酱、生抽、料酒、糖"},
                    {"step": 5, "content": "加少许水焖煮5分钟"},
                    {"step": 6, "content": "大火收汁即可"}
                ],
                "description": "油焖大虾是鲁菜经典菜品，虾肉鲜嫩，色泽红亮。具有补肾壮阳、滋阴养血的功效。",
                "efficacy": ["补肾", "滋阴"],
                "flavor": "咸鲜微甜",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "白灼虾",
                "cuisine_type": "粤菜",
                "main_ingredients": ["基围虾"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "料酒", "香油"],
                "steps": [
                    {"step": 1, "content": "虾洗净，剪去须脚"},
                    {"step": 2, "content": "锅中加水，放入葱姜和料酒烧开"},
                    {"step": 3, "content": "放入虾煮至变色卷曲，约2分钟"},
                    {"step": 4, "content": "捞出沥干，码入盘中"},
                    {"step": 5, "content": "调蘸料：生抽加香油"},
                    {"step": 6, "content": "蘸料食用即可"}
                ],
                "description": "白灼虾是粤菜经典做法，虾肉鲜甜，原汁原味。具有补肾壮阳、滋阴养血的功效。",
                "efficacy": ["补肾", "滋阴"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "10分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "蒜蓉蒸虾",
                "cuisine_type": "粤菜",
                "main_ingredients": ["大虾", "粉丝"],
                "auxiliary_ingredients": ["蒜", "葱"],
                "seasonings": ["生抽", "料酒", "盐", "油"],
                "steps": [
                    {"step": 1, "content": "虾开背去虾线，粉丝泡软"},
                    {"step": 2, "content": "粉丝铺盘底，虾码在粉丝上"},
                    {"step": 3, "content": "蒜切末，用油炸至金黄"},
                    {"step": 4, "content": "将蒜蓉淋在虾上"},
                    {"step": 5, "content": "淋上生抽和料酒"},
                    {"step": 6, "content": "水开后蒸5分钟，撒葱花即可"}
                ],
                "description": "蒜蓉蒸虾是粤菜经典菜品，虾肉鲜嫩，蒜香浓郁。具有补肾壮阳、滋阴养血的功效。",
                "efficacy": ["补肾", "滋阴"],
                "flavor": "蒜香鲜美",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "椒盐虾",
                "cuisine_type": "粤菜",
                "main_ingredients": ["虾"],
                "auxiliary_ingredients": ["蒜", "葱", "辣椒"],
                "seasonings": ["椒盐", "料酒", "淀粉"],
                "steps": [
                    {"step": 1, "content": "虾洗净，剪去须脚，加料酒腌制"},
                    {"step": 2, "content": "虾裹上淀粉"},
                    {"step": 3, "content": "油温七成热，将虾炸至酥脆捞出"},
                    {"step": 4, "content": "锅中留少许油，炒香蒜末和辣椒"},
                    {"step": 5, "content": "放入虾翻炒"},
                    {"step": 6, "content": "撒上椒盐，翻炒均匀即可"}
                ],
                "description": "椒盐虾是粤菜经典菜品，虾壳酥脆，椒盐香浓。具有补肾壮阳、滋阴养血的功效。",
                "efficacy": ["补肾", "滋阴"],
                "flavor": "椒盐香脆",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "避风塘炒虾",
                "cuisine_type": "粤菜",
                "main_ingredients": ["虾", "面包糠"],
                "auxiliary_ingredients": ["蒜", "葱", "辣椒"],
                "seasonings": ["生抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "虾开背去虾线，加料酒、盐腌制"},
                    {"step": 2, "content": "蒜切末，炸至金黄酥脆"},
                    {"step": 3, "content": "面包糠炸至金黄"},
                    {"step": 4, "content": "虾过油炸至酥脆"},
                    {"step": 5, "content": "锅中留油，炒香蒜末、辣椒"},
                    {"step": 6, "content": "放入虾和面包糠翻炒均匀即可"}
                ],
                "description": "避风塘炒虾是香港经典菜品，虾壳酥脆，蒜香浓郁。具有补肾壮阳、滋阴养血的功效。",
                "efficacy": ["补肾", "滋阴"],
                "flavor": "蒜香酥脆",
                "difficulty": "普通",
                "cooking_time": "25分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "红烧大虾",
                "cuisine_type": "家常菜",
                "main_ingredients": ["大虾"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "糖", "番茄酱"],
                "steps": [
                    {"step": 1, "content": "大虾剪去须脚，开背去虾线"},
                    {"step": 2, "content": "锅中放油，将虾煎至两面变红"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、糖、番茄酱"},
                    {"step": 5, "content": "加少许水焖煮3分钟"},
                    {"step": 6, "content": "大火收汁即可"}
                ],
                "description": "红烧大虾是一道经典家常菜，虾肉鲜嫩，色泽红亮。具有补肾壮阳、滋阴养血的功效。",
                "efficacy": ["补肾", "滋阴"],
                "flavor": "咸鲜微甜",
                "difficulty": "简单",
                "cooking_time": "15分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "清蒸螃蟹",
                "cuisine_type": "家常菜",
                "main_ingredients": ["螃蟹"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["醋", "生抽", "姜"],
                "steps": [
                    {"step": 1, "content": "螃蟹刷洗干净"},
                    {"step": 2, "content": "葱切段，姜切片"},
                    {"step": 3, "content": "蒸锅放葱姜，螃蟹肚皮朝上放入"},
                    {"step": 4, "content": "大火蒸15分钟"},
                    {"step": 5, "content": "调蘸料：醋、生抽、姜末混合"},
                    {"step": 6, "content": "蘸料食用即可"}
                ],
                "description": "清蒸螃蟹是保持原汁原味的做法，蟹肉鲜甜，营养丰富。具有清热解毒、养筋活血的功效。",
                "efficacy": ["清热", "滋阴"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "香辣蟹",
                "cuisine_type": "川菜",
                "main_ingredients": ["螃蟹", "干辣椒", "花椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "洋葱"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "糖"],
                "steps": [
                    {"step": 1, "content": "螃蟹处理干净，切块"},
                    {"step": 2, "content": "蟹块裹上淀粉，过油炸至金黄"},
                    {"step": 3, "content": "锅中放油，炒香豆瓣酱、干辣椒、花椒"},
                    {"step": 4, "content": "加入葱姜蒜、洋葱爆香"},
                    {"step": 5, "content": "放入蟹块翻炒"},
                    {"step": 6, "content": "加生抽、料酒、糖调味即可"}
                ],
                "description": "香辣蟹是川菜经典菜品，蟹肉鲜嫩，麻辣鲜香。具有清热解毒、养筋活血的功效。",
                "efficacy": ["清热", "滋阴"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "避风塘炒蟹",
                "cuisine_type": "粤菜",
                "main_ingredients": ["螃蟹", "面包糠"],
                "auxiliary_ingredients": ["蒜", "葱", "辣椒"],
                "seasonings": ["生抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "螃蟹处理干净，切块"},
                    {"step": 2, "content": "蟹块裹上淀粉，过油炸至金黄"},
                    {"step": 3, "content": "蒜切末，炸至金黄酥脆"},
                    {"step": 4, "content": "面包糠炸至金黄"},
                    {"step": 5, "content": "锅中留油，炒香蒜末、辣椒"},
                    {"step": 6, "content": "放入蟹块和面包糠翻炒均匀即可"}
                ],
                "description": "避风塘炒蟹是香港经典菜品，蟹肉鲜嫩，蒜香浓郁。具有清热解毒、养筋活血的功效。",
                "efficacy": ["清热", "滋阴"],
                "flavor": "蒜香酥脆",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "红烧带鱼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["带鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "醋", "糖"],
                "steps": [
                    {"step": 1, "content": "带鱼处理干净，切段，用料酒、盐腌制"},
                    {"step": 2, "content": "带鱼裹上淀粉，煎至两面金黄"},
                    {"step": 3, "content": "锅中留油，炒香葱姜蒜"},
                    {"step": 4, "content": "放入带鱼，加生抽、老抽、料酒、醋、糖"},
                    {"step": 5, "content": "加适量水焖煮10分钟"},
                    {"step": 6, "content": "大火收汁即可"}
                ],
                "description": "红烧带鱼是一道经典家常菜，带鱼鲜嫩，汤汁浓郁。具有补气养血、健脑益智的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "25分钟",
                "calories": "140千卡/100g"
            },
            {
                "name": "干炸带鱼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["带鱼"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["料酒", "盐", "胡椒粉", "淀粉"],
                "steps": [
                    {"step": 1, "content": "带鱼处理干净，切段，用料酒、盐、胡椒粉腌制30分钟"},
                    {"step": 2, "content": "带鱼裹上干淀粉"},
                    {"step": 3, "content": "油温七成热，放入带鱼炸至金黄"},
                    {"step": 4, "content": "捞出沥油"},
                    {"step": 5, "content": "油温升高，复炸一次使外皮酥脆"},
                    {"step": 6, "content": "趁热食用，可蘸椒盐"}
                ],
                "description": "干炸带鱼是一道经典家常菜，外酥里嫩，香气扑鼻。具有补气养血、健脑益智的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜酥脆",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "糖醋带鱼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["带鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["醋", "糖", "番茄酱", "生抽", "淀粉"],
                "steps": [
                    {"step": 1, "content": "带鱼处理干净，切段，用料酒、盐腌制"},
                    {"step": 2, "content": "带鱼裹上淀粉，煎至两面金黄"},
                    {"step": 3, "content": "调糖醋汁：醋、糖、番茄酱、生抽、水混合"},
                    {"step": 4, "content": "锅中留油，炒香葱姜蒜"},
                    {"step": 5, "content": "倒入糖醋汁煮开"},
                    {"step": 6, "content": "放入带鱼翻炒均匀即可"}
                ],
                "description": "糖醋带鱼是一道酸甜可口的家常菜，带鱼鲜嫩，糖醋味浓。具有补气养血、健脑益智的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "酸甜",
                "difficulty": "普通",
                "cooking_time": "25分钟",
                "calories": "160千卡/100g"
            },
            {
                "name": "清蒸扇贝",
                "cuisine_type": "粤菜",
                "main_ingredients": ["扇贝", "粉丝"],
                "auxiliary_ingredients": ["蒜", "葱"],
                "seasonings": ["生抽", "料酒", "油"],
                "steps": [
                    {"step": 1, "content": "扇贝处理干净，粉丝泡软"},
                    {"step": 2, "content": "粉丝铺在扇贝上"},
                    {"step": 3, "content": "蒜切末，用油炸至金黄"},
                    {"step": 4, "content": "将蒜蓉淋在扇贝上"},
                    {"step": 5, "content": "淋上生抽和料酒"},
                    {"step": 6, "content": "水开后蒸5分钟，撒葱花即可"}
                ],
                "description": "清蒸扇贝是粤菜经典菜品，扇贝鲜嫩，蒜香浓郁。具有滋阴补肾、健脑益智的功效。",
                "efficacy": ["滋阴", "补肾"],
                "flavor": "蒜香鲜美",
                "difficulty": "普通",
                "cooking_time": "15分钟",
                "calories": "80千卡/100g"
            },
            {
                "name": "蒜蓉生蚝",
                "cuisine_type": "粤菜",
                "main_ingredients": ["生蚝", "粉丝"],
                "auxiliary_ingredients": ["蒜", "葱", "辣椒"],
                "seasonings": ["生抽", "料酒", "油"],
                "steps": [
                    {"step": 1, "content": "生蚝刷洗干净，撬开壳"},
                    {"step": 2, "content": "粉丝泡软，铺在生蚝上"},
                    {"step": 3, "content": "蒜切末，用油炸至金黄"},
                    {"step": 4, "content": "将蒜蓉淋在生蚝上"},
                    {"step": 5, "content": "淋上生抽和料酒"},
                    {"step": 6, "content": "水开后蒸5分钟，撒葱花和辣椒即可"}
                ],
                "description": "蒜蓉生蚝是粤菜经典菜品，生蚝鲜嫩，蒜香浓郁。生蚝富含锌，有滋阴补肾、益智健脑的功效。",
                "efficacy": ["滋阴", "补肾"],
                "flavor": "蒜香鲜美",
                "difficulty": "普通",
                "cooking_time": "15分钟",
                "calories": "90千卡/100g"
            },
            {
                "name": "红烧鳝鱼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鳝鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒"],
                "seasonings": ["生抽", "老抽", "料酒", "糖", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "鳝鱼处理干净，切段"},
                    {"step": 2, "content": "锅中放油，将鳝鱼煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、糖和适量水"},
                    {"step": 5, "content": "焖煮15分钟"},
                    {"step": 6, "content": "放入青椒，加胡椒粉调味即可"}
                ],
                "description": "红烧鳝鱼是一道经典家常菜，鳝鱼软嫩，汤汁浓郁。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "140千卡/100g"
            },
            {
                "name": "响油鳝丝",
                "cuisine_type": "苏菜",
                "main_ingredients": ["鳝鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "料酒", "胡椒粉", "香油"],
                "steps": [
                    {"step": 1, "content": "鳝鱼处理干净，切丝"},
                    {"step": 2, "content": "鳝丝焯水后沥干"},
                    {"step": 3, "content": "码入盘中，淋上生抽和料酒"},
                    {"step": 4, "content": "撒上葱姜蒜末和胡椒粉"},
                    {"step": 5, "content": "烧热香油"},
                    {"step": 6, "content": "将热油淋在鳝丝上即可"}
                ],
                "description": "响油鳝丝是苏菜经典菜品，鳝丝软嫩，葱香浓郁。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜葱香",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "红烧甲鱼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["甲鱼"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "甲鱼处理干净，切块焯水"},
                    {"step": 2, "content": "锅中放油，炒化冰糖至糖色"},
                    {"step": 3, "content": "放入甲鱼翻炒上色"},
                    {"step": 4, "content": "加入葱姜蒜和香料爆香"},
                    {"step": 5, "content": "加生抽、老抽、料酒和适量水炖1小时"},
                    {"step": 6, "content": "加盐调味，大火收汁即可"}
                ],
                "description": "红烧甲鱼是一道滋补菜品，甲鱼肉质软烂，汤汁浓郁。具有滋阴补肾、养血润燥的功效。",
                "efficacy": ["滋阴", "补肾", "补血"],
                "flavor": "咸鲜",
                "difficulty": "较难",
                "cooking_time": "90分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "清蒸甲鱼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["甲鱼"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞", "红枣"],
                "seasonings": ["料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "甲鱼处理干净，切块"},
                    {"step": 2, "content": "用料酒、盐腌制15分钟"},
                    {"step": 3, "content": "放入蒸碗，加入葱姜、枸杞、红枣"},
                    {"step": 4, "content": "上锅大火蒸1小时"},
                    {"step": 5, "content": "取出后去掉葱姜"},
                    {"step": 6, "content": "即可食用"}
                ],
                "description": "清蒸甲鱼是一道滋补菜品，甲鱼肉质鲜嫩，原汁原味。具有滋阴补肾、养血润燥的功效。",
                "efficacy": ["滋阴", "补肾", "补血"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "80分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "红烧泥鳅",
                "cuisine_type": "家常菜",
                "main_ingredients": ["泥鳅"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "辣椒"],
                "seasonings": ["生抽", "老抽", "料酒", "糖", "醋"],
                "steps": [
                    {"step": 1, "content": "泥鳅处理干净，用盐搓去粘液"},
                    {"step": 2, "content": "锅中放油，将泥鳅煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜蒜、辣椒爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、糖、醋和适量水"},
                    {"step": 5, "content": "焖煮15分钟"},
                    {"step": 6, "content": "大火收汁即可"}
                ],
                "description": "红烧泥鳅是一道家常菜品，泥鳅软嫩，汤汁浓郁。具有补中益气、补肾壮阳的功效。",
                "efficacy": ["补气", "补肾"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "120千卡/100g"
            },
            {
                "name": "泥鳅钻豆腐",
                "cuisine_type": "家常菜",
                "main_ingredients": ["泥鳅", "豆腐"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["盐", "胡椒粉", "香油"],
                "steps": [
                    {"step": 1, "content": "泥鳅养几天去泥沙"},
                    {"step": 2, "content": "豆腐切块放入砂锅，加冷水"},
                    {"step": 3, "content": "放入活泥鳅，小火慢慢加热"},
                    {"step": 4, "content": "泥鳅会钻入豆腐中"},
                    {"step": 5, "content": "煮开后加葱姜蒜、盐、胡椒粉"},
                    {"step": 6, "content": "继续煮15分钟，淋香油即可"}
                ],
                "description": "泥鳅钻豆腐是一道传统名菜，泥鳅鲜嫩，豆腐入味。具有补中益气、补肾壮阳的功效。",
                "efficacy": ["补气", "补肾"],
                "flavor": "鲜美",
                "difficulty": "较难",
                "cooking_time": "40分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "红烧黄鳝",
                "cuisine_type": "家常菜",
                "main_ingredients": ["黄鳝"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒"],
                "seasonings": ["生抽", "老抽", "料酒", "糖", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "黄鳝处理干净，切段"},
                    {"step": 2, "content": "锅中放油，将黄鳝煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、糖和适量水"},
                    {"step": 5, "content": "焖煮15分钟"},
                    {"step": 6, "content": "放入青椒，加胡椒粉调味即可"}
                ],
                "description": "红烧黄鳝是一道经典家常菜，黄鳝软嫩，汤汁浓郁。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "140千卡/100g"
            },
            {
                "name": "黄鳝煲",
                "cuisine_type": "粤菜",
                "main_ingredients": ["黄鳝", "蒜头"],
                "auxiliary_ingredients": ["葱", "姜", "辣椒"],
                "seasonings": ["柱侯酱", "生抽", "料酒", "糖"],
                "steps": [
                    {"step": 1, "content": "黄鳝处理干净，切段"},
                    {"step": 2, "content": "蒜头去皮，整粒备用"},
                    {"step": 3, "content": "砂锅放油，炒香蒜头和葱姜"},
                    {"step": 4, "content": "放入黄鳝翻炒"},
                    {"step": 5, "content": "加柱侯酱、生抽、料酒、糖和适量水"},
                    {"step": 6, "content": "小火煲20分钟即可"}
                ],
                "description": "黄鳝煲是广东传统菜品，黄鳝软嫩，蒜香浓郁。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜蒜香",
                "difficulty": "普通",
                "cooking_time": "35分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "红烧田鸡",
                "cuisine_type": "家常菜",
                "main_ingredients": ["田鸡"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒"],
                "seasonings": ["生抽", "老抽", "料酒", "糖", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "田鸡处理干净，切块"},
                    {"step": 2, "content": "用料酒、盐腌制15分钟"},
                    {"step": 3, "content": "锅中放油，将田鸡煎至变色"},
                    {"step": 4, "content": "加入葱姜蒜爆香"},
                    {"step": 5, "content": "加生抽、老抽、料酒、糖和适量水焖煮15分钟"},
                    {"step": 6, "content": "放入青椒，加胡椒粉调味即可"}
                ],
                "description": "红烧田鸡是一道传统菜品，田鸡肉质鲜嫩，汤汁浓郁。具有补气养血、滋阴补肾的功效。",
                "efficacy": ["补气", "滋阴"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "干锅田鸡",
                "cuisine_type": "川菜",
                "main_ingredients": ["田鸡", "藕片", "土豆片"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "田鸡处理干净，切块，用料酒、盐腌制"},
                    {"step": 2, "content": "藕片、土豆片焯水备用"},
                    {"step": 3, "content": "田鸡过油炸至金黄"},
                    {"step": 4, "content": "锅中放油，炒香豆瓣酱、干辣椒、花椒"},
                    {"step": 5, "content": "放入葱姜蒜爆香"},
                    {"step": 6, "content": "放入田鸡、藕片、土豆片翻炒调味即可"}
                ],
                "description": "干锅田鸡是川菜经典菜品，田鸡肉质鲜嫩，麻辣鲜香。具有补气养血、滋阴补肾的功效。",
                "efficacy": ["补气", "滋阴"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "红烧牛蛙",
                "cuisine_type": "家常菜",
                "main_ingredients": ["牛蛙"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "青椒", "红椒"],
                "seasonings": ["生抽", "老抽", "料酒", "糖", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "牛蛙处理干净，切块"},
                    {"step": 2, "content": "用料酒、盐腌制15分钟"},
                    {"step": 3, "content": "锅中放油，将牛蛙煎至变色"},
                    {"step": 4, "content": "加入葱姜蒜爆香"},
                    {"step": 5, "content": "加生抽、老抽、料酒、糖和适量水焖煮15分钟"},
                    {"step": 6, "content": "放入青红椒，加胡椒粉调味即可"}
                ],
                "description": "红烧牛蛙是一道经典菜品，牛蛙肉质鲜嫩，汤汁浓郁。具有补气养血、滋阴补肾的功效。",
                "efficacy": ["补气", "滋阴"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "干锅牛蛙",
                "cuisine_type": "川菜",
                "main_ingredients": ["牛蛙", "藕片", "土豆片"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "牛蛙处理干净，切块，用料酒、盐腌制"},
                    {"step": 2, "content": "藕片、土豆片焯水备用"},
                    {"step": 3, "content": "牛蛙过油炸至金黄"},
                    {"step": 4, "content": "锅中放油，炒香豆瓣酱、干辣椒、花椒"},
                    {"step": 5, "content": "放入葱姜蒜爆香"},
                    {"step": 6, "content": "放入牛蛙、藕片、土豆片翻炒调味即可"}
                ],
                "description": "干锅牛蛙是川菜经典菜品，牛蛙肉质鲜嫩，麻辣鲜香。具有补气养血、滋阴补肾的功效。",
                "efficacy": ["补气", "滋阴"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "泡椒牛蛙",
                "cuisine_type": "川菜",
                "main_ingredients": ["牛蛙", "泡椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "芹菜"],
                "seasonings": ["料酒", "盐", "胡椒粉", "淀粉"],
                "steps": [
                    {"step": 1, "content": "牛蛙处理干净，切块，用料酒、盐、淀粉腌制"},
                    {"step": 2, "content": "泡椒切段，芹菜切段"},
                    {"step": 3, "content": "锅中放油，将牛蛙滑炒至变色盛出"},
                    {"step": 4, "content": "锅中留油，炒香泡椒和葱姜蒜"},
                    {"step": 5, "content": "放入牛蛙翻炒"},
                    {"step": 6, "content": "放入芹菜，加盐、胡椒粉调味即可"}
                ],
                "description": "泡椒牛蛙是川菜经典菜品，牛蛙肉质鲜嫩，酸辣开胃。具有补气养血、滋阴补肾的功效。",
                "efficacy": ["补气", "滋阴"],
                "flavor": "酸辣",
                "difficulty": "普通",
                "cooking_time": "25分钟",
                "calories": "110千卡/100g"
            },
            {
                "name": "红烧乳鸽",
                "cuisine_type": "粤菜",
                "main_ingredients": ["乳鸽"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "乳鸽处理干净，焯水"},
                    {"step": 2, "content": "锅中放油，将乳鸽煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜和香料爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、冰糖和适量水"},
                    {"step": 5, "content": "大火烧开转小火炖40分钟"},
                    {"step": 6, "content": "加盐调味，大火收汁即可"}
                ],
                "description": "红烧乳鸽是粤菜经典菜品，乳鸽肉质鲜嫩，色泽红亮。具有滋阴补肾、益气养血的功效。",
                "efficacy": ["滋阴", "补肾", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "脆皮乳鸽",
                "cuisine_type": "粤菜",
                "main_ingredients": ["乳鸽"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["麦芽糖", "白醋", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "乳鸽处理干净，用料酒、盐腌制"},
                    {"step": 2, "content": "锅中烧开水，将乳鸽烫皮"},
                    {"step": 3, "content": "调脆皮水：麦芽糖、白醋混合"},
                    {"step": 4, "content": "将脆皮水淋在乳鸽上，晾干"},
                    {"step": 5, "content": "油温六成热，将乳鸽炸至金黄酥脆"},
                    {"step": 6, "content": "切块即可食用"}
                ],
                "description": "脆皮乳鸽是粤菜经典菜品，乳鸽皮脆肉嫩，色泽金黄。具有滋阴补肾、益气养血的功效。",
                "efficacy": ["滋阴", "补肾", "补血"],
                "flavor": "咸鲜酥脆",
                "difficulty": "较难",
                "cooking_time": "60分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "卤乳鸽",
                "cuisine_type": "粤菜",
                "main_ingredients": ["乳鸽"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮", "香叶", "草果"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "乳鸽处理干净，焯水"},
                    {"step": 2, "content": "锅中放水，加入所有香料和调料"},
                    {"step": 3, "content": "大火烧开，煮15分钟成卤水"},
                    {"step": 4, "content": "放入乳鸽，小火卤30分钟"},
                    {"step": 5, "content": "关火浸泡30分钟入味"},
                    {"step": 6, "content": "捞出切块即可食用"}
                ],
                "description": "卤乳鸽是粤菜经典菜品，乳鸽软烂入味，卤香浓郁。具有滋阴补肾、益气养血的功效。",
                "efficacy": ["滋阴", "补肾", "补血"],
                "flavor": "卤香",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "烤乳鸽",
                "cuisine_type": "粤菜",
                "main_ingredients": ["乳鸽"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "料酒", "蜂蜜", "五香粉"],
                "steps": [
                    {"step": 1, "content": "乳鸽处理干净，用调料腌制4小时"},
                    {"step": 2, "content": "烤箱预热200度"},
                    {"step": 3, "content": "乳鸽表面刷蜂蜜水"},
                    {"step": 4, "content": "放入烤箱烤20分钟"},
                    {"step": 5, "content": "翻面再刷蜂蜜水，继续烤15分钟"},
                    {"step": 6, "content": "至表面金黄酥脆即可"}
                ],
                "description": "烤乳鸽是粤菜经典菜品，乳鸽皮脆肉嫩，香气扑鼻。具有滋阴补肾、益气养血的功效。",
                "efficacy": ["滋阴", "补肾", "补血"],
                "flavor": "咸鲜酥脆",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "红烧鹌鹑",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鹌鹑"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "鹌鹑处理干净，焯水"},
                    {"step": 2, "content": "锅中放油，将鹌鹑煎至两面金黄"},
                    {"step": 3, "content": "加入葱姜蒜和香料爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、冰糖和适量水"},
                    {"step": 5, "content": "大火烧开转小火炖40分钟"},
                    {"step": 6, "content": "加盐调味，大火收汁即可"}
                ],
                "description": "红烧鹌鹑是一道滋补菜品，鹌鹑肉质鲜嫩，汤汁浓郁。具有补中益气、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "鹌鹑蛋红烧肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["五花肉", "鹌鹑蛋"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "五花肉切块，焯水去血沫"},
                    {"step": 2, "content": "鹌鹑蛋煮熟去壳"},
                    {"step": 3, "content": "锅中放油，炒化冰糖至糖色"},
                    {"step": 4, "content": "放入五花肉翻炒上色，加入葱姜和香料"},
                    {"step": 5, "content": "加生抽、老抽、料酒和适量水炖1小时"},
                    {"step": 6, "content": "放入鹌鹑蛋继续炖20分钟，加盐调味即可"}
                ],
                "description": "鹌鹑蛋红烧肉是一道经典家常菜，五花肉软糯，鹌鹑蛋入味。具有补气养血、滋阴润燥的功效。",
                "efficacy": ["补气", "补血", "滋阴"],
                "flavor": "咸鲜微甜",
                "difficulty": "普通",
                "cooking_time": "100分钟",
                "calories": "350千卡/100g"
            },
            {
                "name": "虎皮鹌鹑蛋",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鹌鹑蛋"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "老抽", "糖", "醋"],
                "steps": [
                    {"step": 1, "content": "鹌鹑蛋煮熟去壳"},
                    {"step": 2, "content": "油温七成热，将鹌鹑蛋炸至表皮金黄起皱"},
                    {"step": 3, "content": "捞出沥油"},
                    {"step": 4, "content": "锅中留油，炒香葱姜蒜"},
                    {"step": 5, "content": "加生抽、老抽、糖、醋和适量水"},
                    {"step": 6, "content": "放入鹌鹑蛋焖煮5分钟，收汁即可"}
                ],
                "description": "虎皮鹌鹑蛋是一道简单美味的菜品，鹌鹑蛋外皮酥脆，内里嫩滑。具有补气养血的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "红烧鹅肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["鹅肉"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "鹅肉切块，焯水去血沫"},
                    {"step": 2, "content": "锅中放油，炒化冰糖至糖色"},
                    {"step": 3, "content": "放入鹅肉翻炒上色"},
                    {"step": 4, "content": "加入葱姜蒜和香料爆香"},
                    {"step": 5, "content": "加生抽、老抽、料酒和适量水炖1.5小时"},
                    {"step": 6, "content": "加盐调味，大火收汁即可"}
                ],
                "description": "红烧鹅肉是一道滋补菜品，鹅肉软烂，汤汁浓郁。具有益气补虚、和胃止渴的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "120分钟",
                "calories": "250千卡/100g"
            },
            {
                "name": "铁锅炖大鹅",
                "cuisine_type": "东北菜",
                "main_ingredients": ["鹅", "土豆", "粉皮"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "八角"],
                "seasonings": ["生抽", "老抽", "料酒", "盐"],
                "steps": [
                    {"step": 1, "content": "鹅肉切块，焯水去血沫"},
                    {"step": 2, "content": "铁锅放油，炒香鹅肉至出油"},
                    {"step": 3, "content": "加入葱姜蒜、干辣椒、八角爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒翻炒上色"},
                    {"step": 5, "content": "加水炖1.5小时"},
                    {"step": 6, "content": "放入土豆和粉皮继续炖30分钟，加盐调味即可"}
                ],
                "description": "铁锅炖大鹅是东北传统菜品，鹅肉软烂，土豆绵软。具有益气补虚、和胃止渴的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "烧鹅",
                "cuisine_type": "粤菜",
                "main_ingredients": ["鹅"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["麦芽糖", "白醋", "五香粉", "盐"],
                "steps": [
                    {"step": 1, "content": "鹅处理干净，用盐和五香粉腌制"},
                    {"step": 2, "content": "调脆皮水：麦芽糖、白醋混合"},
                    {"step": 3, "content": "将脆皮水淋在鹅身上，晾干"},
                    {"step": 4, "content": "烤箱预热200度"},
                    {"step": 5, "content": "放入烤箱烤1小时至表皮金黄酥脆"},
                    {"step": 6, "content": "切块即可食用"}
                ],
                "description": "烧鹅是粤菜经典烧腊，皮脆肉嫩，色泽金黄。具有益气补虚、和胃止渴的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜酥脆",
                "difficulty": "较难",
                "cooking_time": "90分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "红烧兔肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["兔肉"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "兔肉切块，焯水去血沫"},
                    {"step": 2, "content": "锅中放油，将兔肉煎至变色"},
                    {"step": 3, "content": "加入葱姜蒜和香料爆香"},
                    {"step": 4, "content": "加生抽、老抽、料酒、冰糖和适量水"},
                    {"step": 5, "content": "大火烧开转小火炖1小时"},
                    {"step": 6, "content": "加盐调味，大火收汁即可"}
                ],
                "description": "红烧兔肉是一道滋补菜品，兔肉细嫩，高蛋白低脂肪。具有补中益气、凉血解毒的功效。",
                "efficacy": ["补气", "清热"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "80分钟",
                "calories": "130千卡/100g"
            },
            {
                "name": "麻辣兔头",
                "cuisine_type": "川菜",
                "main_ingredients": ["兔头"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "糖", "十三香"],
                "steps": [
                    {"step": 1, "content": "兔头处理干净，焯水去腥"},
                    {"step": 2, "content": "锅中放油，炒香豆瓣酱、干辣椒、花椒"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "放入兔头，加生抽、料酒、糖、十三香"},
                    {"step": 5, "content": "加适量水，大火烧开转小火卤30分钟"},
                    {"step": 6, "content": "浸泡入味后即可食用"}
                ],
                "description": "麻辣兔头是四川传统小吃，麻辣鲜香，回味无穷。具有补中益气、凉血解毒的功效。",
                "efficacy": ["补气", "清热"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "冷吃兔",
                "cuisine_type": "川菜",
                "main_ingredients": ["兔肉", "干辣椒", "花椒"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "芝麻"],
                "seasonings": ["生抽", "料酒", "糖", "盐"],
                "steps": [
                    {"step": 1, "content": "兔肉切丁，用料酒、盐腌制"},
                    {"step": 2, "content": "锅中放油，将兔肉炸至金黄酥脆"},
                    {"step": 3, "content": "锅中留油，炒香干辣椒和花椒"},
                    {"step": 4, "content": "放入兔肉翻炒"},
                    {"step": 5, "content": "加生抽、糖调味"},
                    {"step": 6, "content": "撒芝麻，晾凉后食用"}
                ],
                "description": "冷吃兔是四川自贡传统菜品，兔肉酥脆，麻辣鲜香。具有补中益气、凉血解毒的功效。",
                "efficacy": ["补气", "清热"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "红烧鹿肉",
                "cuisine_type": "东北菜",
                "main_ingredients": ["鹿肉"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "鹿肉切块，焯水去血沫"},
                    {"step": 2, "content": "锅中放油，炒化冰糖至糖色"},
                    {"step": 3, "content": "放入鹿肉翻炒上色"},
                    {"step": 4, "content": "加入葱姜蒜和香料爆香"},
                    {"step": 5, "content": "加生抽、老抽、料酒和适量水炖1.5小时"},
                    {"step": 6, "content": "加盐调味，大火收汁即可"}
                ],
                "description": "红烧鹿肉是一道滋补菜品，鹿肉细嫩，营养丰富。具有补肾壮阳、益气养血的功效。",
                "efficacy": ["补肾", "补血", "补气"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "120分钟",
                "calories": "140千卡/100g"
            },
            {
                "name": "葱爆羊肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["羊肉", "大葱"],
                "auxiliary_ingredients": ["姜", "蒜"],
                "seasonings": ["生抽", "料酒", "醋", "盐"],
                "steps": [
                    {"step": 1, "content": "羊肉切片，用料酒、生抽腌制"},
                    {"step": 2, "content": "大葱切斜段"},
                    {"step": 3, "content": "锅中放油，大火爆炒羊肉至变色盛出"},
                    {"step": 4, "content": "锅中留油，放入大葱翻炒至断生"},
                    {"step": 5, "content": "倒入羊肉，加生抽、醋、盐调味"},
                    {"step": 6, "content": "大火翻炒均匀即可"}
                ],
                "description": "葱爆羊肉是一道经典家常菜，羊肉嫩滑，葱香浓郁。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "咸鲜葱香",
                "difficulty": "普通",
                "cooking_time": "15分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "红烧羊肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["羊肉"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "八角", "桂皮", "花椒"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "羊肉切块，焯水去血沫"},
                    {"step": 2, "content": "锅中放油，炒化冰糖至糖色"},
                    {"step": 3, "content": "放入羊肉翻炒上色"},
                    {"step": 4, "content": "加入葱姜蒜和香料爆香"},
                    {"step": 5, "content": "加生抽、老抽、料酒和适量水炖1.5小时"},
                    {"step": 6, "content": "加盐调味，大火收汁即可"}
                ],
                "description": "红烧羊肉是一道经典家常菜，羊肉软烂，汤汁浓郁。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "120分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "清炖羊肉",
                "cuisine_type": "家常菜",
                "main_ingredients": ["羊肉"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞", "红枣"],
                "seasonings": ["料酒", "盐", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "羊肉切块，焯水去血沫"},
                    {"step": 2, "content": "将羊肉、姜片放入砂锅"},
                    {"step": 3, "content": "加足量水，大火烧开撇去浮沫"},
                    {"step": 4, "content": "转小火炖1.5小时"},
                    {"step": 5, "content": "加入枸杞和红枣继续炖30分钟"},
                    {"step": 6, "content": "加盐、胡椒粉调味，撒葱花即可"}
                ],
                "description": "清炖羊肉是一道滋补汤品，羊肉软烂，汤汁鲜美。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "120分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "羊肉萝卜汤",
                "cuisine_type": "汤",
                "main_ingredients": ["羊肉", "白萝卜"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞"],
                "seasonings": ["料酒", "盐", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "羊肉切块，焯水去血沫"},
                    {"step": 2, "content": "白萝卜去皮切块"},
                    {"step": 3, "content": "将羊肉、姜片放入砂锅"},
                    {"step": 4, "content": "加足量水，大火烧开转小火炖1小时"},
                    {"step": 5, "content": "加入萝卜继续炖30分钟"},
                    {"step": 6, "content": "加盐、胡椒粉调味，撒枸杞和葱花即可"}
                ],
                "description": "羊肉萝卜汤是一道滋补汤品，羊肉软烂，萝卜清甜。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气", "消食"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "100分钟",
                "calories": "140千卡/100g"
            },
            {
                "name": "羊肉火锅",
                "cuisine_type": "火锅",
                "main_ingredients": ["羊肉片", "白菜", "豆腐", "粉丝"],
                "auxiliary_ingredients": ["葱", "姜", "枸杞", "红枣"],
                "seasonings": ["芝麻酱", "韭菜花", "腐乳", "辣椒油"],
                "steps": [
                    {"step": 1, "content": "锅中放水，加入葱姜、枸杞、红枣煮开"},
                    {"step": 2, "content": "调蘸料：芝麻酱、韭菜花、腐乳、辣椒油混合"},
                    {"step": 3, "content": "汤开后涮羊肉片"},
                    {"step": 4, "content": "涮白菜、豆腐、粉丝等配菜"},
                    {"step": 5, "content": "蘸料食用"},
                    {"step": 6, "content": "最后喝汤"}
                ],
                "description": "羊肉火锅是冬季经典美食，羊肉鲜嫩，汤汁鲜美。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "手抓羊肉",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["羊肉"],
                "auxiliary_ingredients": ["葱", "姜", "洋葱"],
                "seasonings": ["盐", "胡椒粉", "孜然粉"],
                "steps": [
                    {"step": 1, "content": "羊肉切块，冷水下锅焯水"},
                    {"step": 2, "content": "另起锅，放入羊肉、葱姜，加足量水"},
                    {"step": 3, "content": "大火烧开，撇去浮沫"},
                    {"step": 4, "content": "转小火煮1.5小时至软烂"},
                    {"step": 5, "content": "捞出羊肉，撒盐、胡椒粉、孜然粉"},
                    {"step": 6, "content": "配洋葱丝食用"}
                ],
                "description": "手抓羊肉是新疆传统美食，羊肉软烂，原汁原味。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "120分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "羊肉串",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["羊肉"],
                "auxiliary_ingredients": ["洋葱"],
                "seasonings": ["孜然粉", "辣椒粉", "盐"],
                "steps": [
                    {"step": 1, "content": "羊肉切块，用洋葱水腌制30分钟"},
                    {"step": 2, "content": "用竹签将羊肉串好"},
                    {"step": 3, "content": "炭火或烤箱预热"},
                    {"step": 4, "content": "将羊肉串放在火上烤"},
                    {"step": 5, "content": "烤至两面金黄，撒孜然粉、辣椒粉、盐"},
                    {"step": 6, "content": "继续烤1分钟即可"}
                ],
                "description": "羊肉串是新疆传统美食，羊肉鲜嫩，孜然香浓。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "孜然香辣",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "大盘鸡",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["鸡肉", "土豆", "青椒", "皮带面"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["豆瓣酱", "生抽", "料酒", "糖"],
                "steps": [
                    {"step": 1, "content": "鸡肉切块焯水，土豆切块"},
                    {"step": 2, "content": "锅中放油，炒香豆瓣酱、干辣椒、花椒"},
                    {"step": 3, "content": "放入鸡块翻炒上色"},
                    {"step": 4, "content": "加葱姜蒜、生抽、料酒、糖和适量水炖30分钟"},
                    {"step": 5, "content": "放入土豆继续炖15分钟"},
                    {"step": 6, "content": "放入青椒，配煮熟的皮带面即可"}
                ],
                "description": "大盘鸡是新疆传统名菜，鸡肉软烂，土豆绵软，面条劲道。具有温中益气、补精填髓的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "新疆抓饭",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["大米", "羊肉", "胡萝卜", "洋葱"],
                "auxiliary_ingredients": ["葡萄干", "杏干"],
                "seasonings": ["盐", "孜然粉"],
                "steps": [
                    {"step": 1, "content": "大米洗净浸泡，羊肉切块，胡萝卜切丝"},
                    {"step": 2, "content": "锅中放油，将羊肉煎至金黄"},
                    {"step": 3, "content": "放入洋葱炒香"},
                    {"step": 4, "content": "放入胡萝卜翻炒"},
                    {"step": 5, "content": "加入大米和水，撒葡萄干、杏干"},
                    {"step": 6, "content": "焖煮30分钟，拌匀加盐调味即可"}
                ],
                "description": "新疆抓饭是新疆传统美食，米饭香软，羊肉鲜嫩。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜微甜",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "250千卡/100g"
            },
            {
                "name": "馕包肉",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["羊肉", "馕"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "洋葱", "青椒"],
                "seasonings": ["生抽", "料酒", "孜然粉", "盐"],
                "steps": [
                    {"step": 1, "content": "羊肉切块焯水"},
                    {"step": 2, "content": "锅中放油，炒香羊肉和葱姜蒜"},
                    {"step": 3, "content": "加生抽、料酒、孜然粉和适量水炖1小时"},
                    {"step": 4, "content": "馕切块，铺在盘底"},
                    {"step": 5, "content": "将炖好的羊肉浇在馕上"},
                    {"step": 6, "content": "撒上洋葱丝和青椒丝即可"}
                ],
                "description": "馕包肉是新疆传统美食，羊肉软烂，馕吸满汤汁。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "80分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "烤包子",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["面粉", "羊肉", "洋葱"],
                "auxiliary_ingredients": [],
                "seasonings": ["盐", "胡椒粉", "孜然粉"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒30分钟"},
                    {"step": 2, "content": "羊肉切丁，洋葱切丁，加盐、胡椒粉、孜然粉拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀成薄皮"},
                    {"step": 4, "content": "包入馅料，捏成方形"},
                    {"step": 5, "content": "烤箱预热220度"},
                    {"step": 6, "content": "放入烤15分钟至金黄即可"}
                ],
                "description": "烤包子是新疆传统美食，外皮酥脆，内馅鲜嫩。具有补中益气、温补肾阳的功效。",
                "efficacy": ["补气", "补肾"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "拉条子",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["面粉", "羊肉", "青椒", "番茄"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "洋葱"],
                "seasonings": ["番茄酱", "生抽", "盐"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒1小时后拉成面条"},
                    {"step": 2, "content": "面条煮熟捞出"},
                    {"step": 3, "content": "羊肉切丝，青椒、番茄、洋葱切丝"},
                    {"step": 4, "content": "锅中放油，炒香羊肉和葱姜蒜"},
                    {"step": 5, "content": "放入蔬菜翻炒，加番茄酱、生抽、盐调味"},
                    {"step": 6, "content": "浇在面条上拌匀即可"}
                ],
                "description": "拉条子是新疆传统面食，面条劲道，配菜丰富。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "椒麻鸡",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["三黄鸡"],
                "auxiliary_ingredients": ["葱", "姜", "花椒", "辣椒", "洋葱", "青椒"],
                "seasonings": ["生抽", "醋", "盐", "糖"],
                "steps": [
                    {"step": 1, "content": "三黄鸡冷水下锅，加葱姜煮至熟透，捞出过冰水"},
                    {"step": 2, "content": "花椒和辣椒用油炸香，制成椒麻油"},
                    {"step": 3, "content": "鸡肉撕成条"},
                    {"step": 4, "content": "洋葱、青椒切丝"},
                    {"step": 5, "content": "将鸡肉、洋葱、青椒放入碗中"},
                    {"step": 6, "content": "加椒麻油、生抽、醋、盐、糖拌匀即可"}
                ],
                "description": "椒麻鸡是新疆传统菜品，鸡肉嫩滑，椒麻鲜香。具有温中益气、补精填髓的功效。",
                "efficacy": ["补气", "增强免疫力"],
                "flavor": "椒麻",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "胡辣羊蹄",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["羊蹄"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "干辣椒", "花椒"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "羊蹄处理干净，焯水去腥"},
                    {"step": 2, "content": "锅中放油，炒香干辣椒、花椒、葱姜蒜"},
                    {"step": 3, "content": "放入羊蹄，加生抽、老抽、料酒、冰糖"},
                    {"step": 4, "content": "加适量水，大火烧开转小火炖2小时"},
                    {"step": 5, "content": "加盐调味，继续炖至软烂"},
                    {"step": 6, "content": "大火收汁即可"}
                ],
                "description": "胡辣羊蹄是新疆传统小吃，羊蹄软糯，麻辣鲜香。具有补肾壮阳、强筋健骨的功效。",
                "efficacy": ["补肾", "补血"],
                "flavor": "麻辣",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "缸子肉",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["羊肉", "胡萝卜", "洋葱"],
                "auxiliary_ingredients": ["葡萄干", "杏干"],
                "seasonings": ["盐", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "羊肉切块，胡萝卜切块，洋葱切丝"},
                    {"step": 2, "content": "将羊肉、胡萝卜、洋葱放入搪瓷缸中"},
                    {"step": 3, "content": "加水没过食材"},
                    {"step": 4, "content": "放入葡萄干、杏干"},
                    {"step": 5, "content": "将缸子放在火上炖煮1小时"},
                    {"step": 6, "content": "加盐、胡椒粉调味即可"}
                ],
                "description": "缸子肉是新疆传统美食，羊肉软烂，汤汁鲜美。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "70分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "过油肉拌面",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["面粉", "羊肉", "青椒", "番茄"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "洋葱"],
                "seasonings": ["番茄酱", "生抽", "醋", "盐"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒1小时后拉成面条"},
                    {"step": 2, "content": "面条煮熟捞出"},
                    {"step": 3, "content": "羊肉切片，过油炸至变色"},
                    {"step": 4, "content": "锅中留油，炒香葱姜蒜和洋葱"},
                    {"step": 5, "content": "放入羊肉、青椒、番茄翻炒，加番茄酱、生抽、醋、盐调味"},
                    {"step": 6, "content": "浇在面条上拌匀即可"}
                ],
                "description": "过油肉拌面是新疆传统面食，面条劲道，配菜丰富。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜微酸",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "240千卡/100g"
            },
            {
                "name": "羊肉抓饭",
                "cuisine_type": "新疆菜",
                "main_ingredients": ["大米", "羊肉", "胡萝卜", "洋葱"],
                "auxiliary_ingredients": ["葡萄干"],
                "seasonings": ["盐", "孜然粉"],
                "steps": [
                    {"step": 1, "content": "大米洗净浸泡，羊肉切块，胡萝卜切丝"},
                    {"step": 2, "content": "锅中放油，将羊肉煎至金黄"},
                    {"step": 3, "content": "放入洋葱炒香"},
                    {"step": 4, "content": "放入胡萝卜翻炒"},
                    {"step": 5, "content": "加入大米和水，撒葡萄干"},
                    {"step": 6, "content": "焖煮30分钟，拌匀加盐调味即可"}
                ],
                "description": "羊肉抓饭是新疆传统美食，米饭香软，羊肉鲜嫩。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃", "补肾"],
                "flavor": "咸鲜微甜",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "260千卡/100g"
            },
            {
                "name": "羊肉泡馍",
                "cuisine_type": "西北菜",
                "main_ingredients": ["羊肉", "馍", "粉丝"],
                "auxiliary_ingredients": ["葱", "姜", "香菜", "木耳", "黄花菜"],
                "seasonings": ["盐", "胡椒粉", "辣椒油"],
                "steps": [
                    {"step": 1, "content": "羊肉炖煮2小时至软烂，留汤备用"},
                    {"step": 2, "content": "馍掰成小块"},
                    {"step": 3, "content": "粉丝、木耳、黄花菜泡发"},
                    {"step": 4, "content": "将馍、粉丝、木耳、黄花菜放入碗中"},
                    {"step": 5, "content": "浇上热羊肉汤和羊肉片"},
                    {"step": 6, "content": "撒香菜，加辣椒油即可"}
                ],
                "description": "羊肉泡馍是陕西传统美食，汤鲜肉烂，馍筋道。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "肉夹馍",
                "cuisine_type": "西北菜",
                "main_ingredients": ["面粉", "五花肉"],
                "auxiliary_ingredients": ["葱", "姜", "八角", "桂皮", "香叶"],
                "seasonings": ["生抽", "老抽", "料酒", "冰糖", "盐"],
                "steps": [
                    {"step": 1, "content": "五花肉切块，加香料和调料炖煮2小时至软烂"},
                    {"step": 2, "content": "面粉加酵母和成面团，发酵后分成小剂子"},
                    {"step": 3, "content": "擀成饼状，烙至两面金黄"},
                    {"step": 4, "content": "将饼从中间切开"},
                    {"step": 5, "content": "五花肉剁碎，加青椒末"},
                    {"step": 6, "content": "将肉夹入饼中即可"}
                ],
                "description": "肉夹馍是陕西传统小吃，馍酥肉香，肥而不腻。具有补气养血、滋阴润燥的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "180分钟",
                "calories": "300千卡/100g"
            },
            {
                "name": "凉皮",
                "cuisine_type": "西北菜",
                "main_ingredients": ["面粉", "黄瓜", "豆芽"],
                "auxiliary_ingredients": ["蒜", "香菜", "花生碎"],
                "seasonings": ["醋", "生抽", "辣椒油", "芝麻酱", "盐"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，洗出面浆，沉淀后蒸成凉皮"},
                    {"step": 2, "content": "凉皮切条"},
                    {"step": 3, "content": "黄瓜切丝，豆芽焯水"},
                    {"step": 4, "content": "蒜切末，香菜切段"},
                    {"step": 5, "content": "将凉皮、黄瓜、豆芽放入碗中"},
                    {"step": 6, "content": "加醋、生抽、辣椒油、芝麻酱、盐，撒花生碎和香菜即可"}
                ],
                "description": "凉皮是陕西传统小吃，凉皮筋道，酸辣爽口。具有清热解毒、开胃消食的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "酸辣",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "150千卡/100g"
            },
            {
                "name": "臊子面",
                "cuisine_type": "西北菜",
                "main_ingredients": ["面条", "猪肉", "豆腐干", "木耳", "胡萝卜"],
                "auxiliary_ingredients": ["葱", "姜", "蒜", "鸡蛋"],
                "seasonings": ["醋", "生抽", "辣椒面", "盐"],
                "steps": [
                    {"step": 1, "content": "猪肉切丁，豆腐干、木耳、胡萝卜切丁"},
                    {"step": 2, "content": "锅中放油，炒香肉丁，加葱姜蒜"},
                    {"step": 3, "content": "放入蔬菜丁翻炒，加生抽、醋、盐调味成臊子"},
                    {"step": 4, "content": "鸡蛋摊成蛋皮，切菱形片"},
                    {"step": 5, "content": "面条煮熟捞入碗中"},
                    {"step": 6, "content": "浇上臊子和蛋皮即可"}
                ],
                "description": "臊子面是陕西传统面食，面条筋道，臊子丰富。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "酸辣",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "油泼面",
                "cuisine_type": "西北菜",
                "main_ingredients": ["面粉", "青菜", "辣椒面"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "醋", "盐"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒1小时后拉成宽面条"},
                    {"step": 2, "content": "面条煮熟，青菜焯水"},
                    {"step": 3, "content": "将面条和青菜捞入碗中"},
                    {"step": 4, "content": "撒上葱姜蒜末和辣椒面"},
                    {"step": 5, "content": "烧热油，淋在辣椒面上"},
                    {"step": 6, "content": "加生抽、醋、盐拌匀即可"}
                ],
                "description": "油泼面是陕西传统面食，面条筋道，油泼辣子香浓。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "biangbiang面",
                "cuisine_type": "西北菜",
                "main_ingredients": ["面粉", "番茄", "鸡蛋", "青菜"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "醋", "辣椒面", "盐"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒1小时后擀成宽面条"},
                    {"step": 2, "content": "面条煮熟，青菜焯水"},
                    {"step": 3, "content": "番茄炒蛋做成浇头"},
                    {"step": 4, "content": "将面条和青菜捞入碗中"},
                    {"step": 5, "content": "浇上番茄炒蛋，撒上葱姜蒜末和辣椒面"},
                    {"step": 6, "content": "淋热油，加生抽、醋、盐拌匀即可"}
                ],
                "description": "biangbiang面是陕西传统面食，面条宽厚筋道，配料丰富。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "260千卡/100g"
            },
            {
                "name": "葫芦头",
                "cuisine_type": "西北菜",
                "main_ingredients": ["猪大肠", "馍", "粉丝"],
                "auxiliary_ingredients": ["葱", "姜", "香菜", "木耳"],
                "seasonings": ["盐", "胡椒粉", "辣椒油"],
                "steps": [
                    {"step": 1, "content": "猪大肠反复清洗干净，炖煮2小时至软烂"},
                    {"step": 2, "content": "馍掰成小块"},
                    {"step": 3, "content": "粉丝、木耳泡发"},
                    {"step": 4, "content": "将馍、粉丝、木耳放入碗中"},
                    {"step": 5, "content": "浇上热肠汤和大肠片"},
                    {"step": 6, "content": "撒香菜，加辣椒油即可"}
                ],
                "description": "葫芦头是陕西传统美食，汤鲜肉烂，馍筋道。具有补中益气、润肠通便的功效。",
                "efficacy": ["补气", "消食"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "胡辣汤",
                "cuisine_type": "西北菜",
                "main_ingredients": ["牛肉", "面筋", "粉条", "花生"],
                "auxiliary_ingredients": ["葱", "姜", "木耳", "黄花菜"],
                "seasonings": ["胡椒粉", "醋", "盐", "淀粉"],
                "steps": [
                    {"step": 1, "content": "牛肉切丁，面筋切块，粉条泡软"},
                    {"step": 2, "content": "锅中放水，放入牛肉、葱姜煮开"},
                    {"step": 3, "content": "放入面筋、粉条、花生、木耳、黄花菜"},
                    {"step": 4, "content": "加胡椒粉、醋、盐调味"},
                    {"step": 5, "content": "用水淀粉勾芡"},
                    {"step": 6, "content": "淋香油即可"}
                ],
                "description": "胡辣汤是河南传统早餐，汤汁浓稠，香辣开胃。具有开胃消食、驱寒暖身的功效。",
                "efficacy": ["消食", "养胃"],
                "flavor": "香辣",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "烩面",
                "cuisine_type": "西北菜",
                "main_ingredients": ["面粉", "羊肉", "海带", "豆腐皮"],
                "auxiliary_ingredients": ["葱", "姜", "香菜", "木耳"],
                "seasonings": ["盐", "胡椒粉", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒1小时后拉成宽面条"},
                    {"step": 2, "content": "羊肉炖煮2小时成高汤"},
                    {"step": 3, "content": "海带、豆腐皮、木耳泡发"},
                    {"step": 4, "content": "面条煮熟捞入碗中"},
                    {"step": 5, "content": "浇上羊肉汤，放入羊肉片、海带、豆腐皮、木耳"},
                    {"step": 6, "content": "撒香菜，加盐、胡椒粉、香油即可"}
                ],
                "description": "烩面是河南传统面食，面条筋道，汤汁鲜美。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "羊肉烩面",
                "cuisine_type": "西北菜",
                "main_ingredients": ["面粉", "羊肉", "海带", "豆腐皮", "粉条"],
                "auxiliary_ingredients": ["葱", "姜", "香菜", "木耳", "黄花菜"],
                "seasonings": ["盐", "胡椒粉", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒1小时后拉成宽面条"},
                    {"step": 2, "content": "羊肉炖煮2小时成高汤"},
                    {"step": 3, "content": "海带、豆腐皮、木耳、黄花菜、粉条泡发"},
                    {"step": 4, "content": "面条煮熟捞入碗中"},
                    {"step": 5, "content": "浇上羊肉汤，放入羊肉片和配菜"},
                    {"step": 6, "content": "撒香菜，加盐、胡椒粉、香油即可"}
                ],
                "description": "羊肉烩面是河南传统面食，面条筋道，羊肉软烂，汤汁鲜美。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "150分钟",
                "calories": "240千卡/100g"
            },
            {
                "name": "水煎包",
                "cuisine_type": "西北菜",
                "main_ingredients": ["面粉", "猪肉", "韭菜"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加酵母和成面团，发酵"},
                    {"step": 2, "content": "猪肉剁碎，加韭菜、调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，包入馅料"},
                    {"step": 4, "content": "平底锅放油，放入包子煎至底部金黄"},
                    {"step": 5, "content": "加少许水，盖盖焖至水干"},
                    {"step": 6, "content": "煎至底部酥脆即可"}
                ],
                "description": "水煎包是河南传统小吃，外皮酥脆，内馅鲜嫩。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "250千卡/100g"
            },
            {
                "name": "锅贴",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "猪肉", "韭菜"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒30分钟"},
                    {"step": 2, "content": "猪肉剁碎，加韭菜、调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀皮包入馅料"},
                    {"step": 4, "content": "平底锅放油，放入锅贴煎至底部金黄"},
                    {"step": 5, "content": "加少许水，盖盖焖至水干"},
                    {"step": 6, "content": "煎至底部酥脆即可"}
                ],
                "description": "锅贴是一道经典小吃，外皮酥脆，内馅鲜嫩。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "240千卡/100g"
            },
            {
                "name": "韭菜盒子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "韭菜", "鸡蛋"],
                "auxiliary_ingredients": ["虾皮"],
                "seasonings": ["盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加开水烫成面团，醒30分钟"},
                    {"step": 2, "content": "韭菜切碎，鸡蛋炒碎，加虾皮、盐、香油拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀成薄皮"},
                    {"step": 4, "content": "包入馅料，捏紧边缘"},
                    {"step": 5, "content": "平底锅放油，放入韭菜盒子"},
                    {"step": 6, "content": "煎至两面金黄即可"}
                ],
                "description": "韭菜盒子是一道传统小吃，外皮酥脆，内馅鲜香。具有补肾壮阳、温中行气的功效。",
                "efficacy": ["补肾", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "馅饼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "猪肉", "韭菜"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成软面团，醒30分钟"},
                    {"step": 2, "content": "猪肉剁碎，加韭菜、调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，包入馅料"},
                    {"step": 4, "content": "按扁成饼状"},
                    {"step": 5, "content": "平底锅放油，放入馅饼"},
                    {"step": 6, "content": "煎至两面金黄即可"}
                ],
                "description": "馅饼是一道传统小吃，外皮酥脆，内馅鲜嫩。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "260千卡/100g"
            },
            {
                "name": "煎饼果子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "绿豆面", "鸡蛋", "油条"],
                "auxiliary_ingredients": ["葱", "香菜", "生菜"],
                "seasonings": ["甜面酱", "辣椒酱"],
                "steps": [
                    {"step": 1, "content": "面粉和绿豆面混合，加水调成面糊"},
                    {"step": 2, "content": "平底锅刷油，倒入面糊摊成薄饼"},
                    {"step": 3, "content": "打入鸡蛋摊开，撒葱花"},
                    {"step": 4, "content": "翻面，刷甜面酱和辣椒酱"},
                    {"step": 5, "content": "放入油条、生菜、香菜"},
                    {"step": 6, "content": "卷起即可"}
                ],
                "description": "煎饼果子是天津传统早餐，外皮酥脆，内馅丰富。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "15分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "手抓饼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉"],
                "auxiliary_ingredients": ["葱", "油"],
                "seasonings": ["盐"],
                "steps": [
                    {"step": 1, "content": "面粉加开水烫成面团，醒30分钟"},
                    {"step": 2, "content": "面团擀薄，刷油，撒葱花和盐"},
                    {"step": 3, "content": "卷起，盘成圆饼，再擀薄"},
                    {"step": 4, "content": "平底锅放油，放入饼"},
                    {"step": 5, "content": "煎至两面金黄"},
                    {"step": 6, "content": "用筷子打散即可"}
                ],
                "description": "手抓饼是一道传统小吃，外酥里嫩，层次分明。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜葱香",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "320千卡/100g"
            },
            {
                "name": "葱油饼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "葱"],
                "auxiliary_ingredients": [],
                "seasonings": ["盐", "油"],
                "steps": [
                    {"step": 1, "content": "面粉加开水烫成面团，醒30分钟"},
                    {"step": 2, "content": "面团擀薄，刷油，撒葱花和盐"},
                    {"step": 3, "content": "卷起，盘成圆饼，再擀薄"},
                    {"step": 4, "content": "平底锅放油，放入饼"},
                    {"step": 5, "content": "煎至两面金黄"},
                    {"step": 6, "content": "切块即可"}
                ],
                "description": "葱油饼是一道传统小吃，外酥里嫩，葱香浓郁。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "葱香",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "300千卡/100g"
            },
            {
                "name": "鸡蛋灌饼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "鸡蛋"],
                "auxiliary_ingredients": ["葱", "生菜"],
                "seasonings": ["甜面酱", "辣椒酱", "盐"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒30分钟"},
                    {"step": 2, "content": "面团擀薄，刷油，卷起再擀薄"},
                    {"step": 3, "content": "平底锅放油，放入饼煎至鼓起"},
                    {"step": 4, "content": "用筷子戳洞，灌入蛋液"},
                    {"step": 5, "content": "翻面煎至金黄"},
                    {"step": 6, "content": "刷酱，放入生菜卷起即可"}
                ],
                "description": "鸡蛋灌饼是一道传统早餐，外酥里嫩，蛋香浓郁。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "20分钟",
                "calories": "260千卡/100g"
            },
            {
                "name": "肉饼",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "猪肉"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加开水烫成面团，醒30分钟"},
                    {"step": 2, "content": "猪肉剁碎，加调料拌匀成馅"},
                    {"step": 3, "content": "面团擀薄，铺上肉馅"},
                    {"step": 4, "content": "卷起，盘成圆饼，再擀薄"},
                    {"step": 5, "content": "平底锅放油，放入饼"},
                    {"step": 6, "content": "煎至两面金黄即可"}
                ],
                "description": "肉饼是一道传统小吃，外酥里嫩，肉馅鲜美。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "酱肉包子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "猪肉"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["甜面酱", "生抽", "料酒", "糖"],
                "steps": [
                    {"step": 1, "content": "面粉加酵母和成面团，发酵"},
                    {"step": 2, "content": "猪肉切丁，用甜面酱炒制成酱肉"},
                    {"step": 3, "content": "面团分成小剂子，擀皮"},
                    {"step": 4, "content": "包入酱肉馅"},
                    {"step": 5, "content": "放入蒸笼，醒发20分钟"},
                    {"step": 6, "content": "大火蒸15分钟即可"}
                ],
                "description": "酱肉包子是一道传统面点，皮软馅香，酱香浓郁。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "酱香",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "260千卡/100g"
            },
            {
                "name": "猪肉大葱包子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "猪肉", "大葱"],
                "auxiliary_ingredients": ["姜"],
                "seasonings": ["生抽", "盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加酵母和成面团，发酵"},
                    {"step": 2, "content": "猪肉剁碎，加大葱、调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀皮"},
                    {"step": 4, "content": "包入肉馅"},
                    {"step": 5, "content": "放入蒸笼，醒发20分钟"},
                    {"step": 6, "content": "大火蒸15分钟即可"}
                ],
                "description": "猪肉大葱包子是一道传统面点，皮软馅香，葱香浓郁。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "葱香",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "250千卡/100g"
            },
            {
                "name": "韭菜猪肉饺子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "猪肉", "韭菜"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒30分钟"},
                    {"step": 2, "content": "猪肉剁碎，加韭菜、调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀皮"},
                    {"step": 4, "content": "包入馅料，捏成饺子"},
                    {"step": 5, "content": "锅中烧水，放入饺子"},
                    {"step": 6, "content": "煮至饺子浮起即可"}
                ],
                "description": "韭菜猪肉饺子是一道传统面点，皮薄馅大，鲜香可口。具有补肾壮阳、温中行气的功效。",
                "efficacy": ["补肾", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "230千卡/100g"
            },
            {
                "name": "白菜猪肉饺子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "猪肉", "白菜"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒30分钟"},
                    {"step": 2, "content": "猪肉剁碎，白菜切碎挤水，加调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀皮"},
                    {"step": 4, "content": "包入馅料，捏成饺子"},
                    {"step": 5, "content": "锅中烧水，放入饺子"},
                    {"step": 6, "content": "煮至饺子浮起即可"}
                ],
                "description": "白菜猪肉饺子是一道传统面点，皮薄馅大，鲜香可口。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "三鲜饺子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "猪肉", "虾仁", "韭菜"],
                "auxiliary_ingredients": ["鸡蛋"],
                "seasonings": ["生抽", "盐", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒30分钟"},
                    {"step": 2, "content": "猪肉剁碎，虾仁切丁，韭菜切碎，鸡蛋炒碎，加调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀皮"},
                    {"step": 4, "content": "包入馅料，捏成饺子"},
                    {"step": 5, "content": "锅中烧水，放入饺子"},
                    {"step": 6, "content": "煮至饺子浮起即可"}
                ],
                "description": "三鲜饺子是一道传统面点，皮薄馅大，鲜香可口。具有补肾壮阳、滋阴养血的功效。",
                "efficacy": ["补肾", "滋阴"],
                "flavor": "鲜美",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "240千卡/100g"
            },
            {
                "name": "牛肉饺子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "牛肉", "洋葱"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "盐", "胡椒粉", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒30分钟"},
                    {"step": 2, "content": "牛肉剁碎，洋葱切碎，加调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀皮"},
                    {"step": 4, "content": "包入馅料，捏成饺子"},
                    {"step": 5, "content": "锅中烧水，放入饺子"},
                    {"step": 6, "content": "煮至饺子浮起即可"}
                ],
                "description": "牛肉饺子是一道传统面点，皮薄馅大，鲜香可口。具有补气养血、强筋健骨的功效。",
                "efficacy": ["补气", "补血"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "230千卡/100g"
            },
            {
                "name": "羊肉饺子",
                "cuisine_type": "家常菜",
                "main_ingredients": ["面粉", "羊肉", "胡萝卜"],
                "auxiliary_ingredients": ["葱", "姜"],
                "seasonings": ["生抽", "盐", "胡椒粉", "香油"],
                "steps": [
                    {"step": 1, "content": "面粉加水和成面团，醒30分钟"},
                    {"step": 2, "content": "羊肉剁碎，胡萝卜切碎，加调料拌匀成馅"},
                    {"step": 3, "content": "面团分成小剂子，擀皮"},
                    {"step": 4, "content": "包入馅料，捏成饺子"},
                    {"step": 5, "content": "锅中烧水，放入饺子"},
                    {"step": 6, "content": "煮至饺子浮起即可"}
                ],
                "description": "羊肉饺子是一道传统面点，皮薄馅大，鲜香可口。具有温补肾阳、益气补虚的功效。",
                "efficacy": ["补肾", "补气"],
                "flavor": "咸鲜",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "240千卡/100g"
            },
            {
                "name": "馄饨",
                "cuisine_type": "家常菜",
                "main_ingredients": ["馄饨皮", "猪肉", "虾仁"],
                "auxiliary_ingredients": ["葱", "姜", "紫菜", "虾皮", "香菜"],
                "seasonings": ["生抽", "盐", "香油", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "猪肉剁碎，加虾仁、调料拌匀成馅"},
                    {"step": 2, "content": "馄饨皮包入馅料，捏成馄饨"},
                    {"step": 3, "content": "碗中放入紫菜、虾皮、香菜、生抽、盐、香油"},
                    {"step": 4, "content": "锅中烧水，放入馄饨"},
                    {"step": 5, "content": "煮至馄饨浮起"},
                    {"step": 6, "content": "连汤倒入碗中即可"}
                ],
                "description": "馄饨是一道传统面点，皮薄馅嫩，汤鲜味美。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "小馄饨",
                "cuisine_type": "家常菜",
                "main_ingredients": ["馄饨皮", "猪肉"],
                "auxiliary_ingredients": ["葱", "姜", "紫菜", "虾皮", "蛋皮", "香菜"],
                "seasonings": ["生抽", "盐", "香油", "胡椒粉"],
                "steps": [
                    {"step": 1, "content": "猪肉剁碎，加调料拌匀成馅"},
                    {"step": 2, "content": "小馄饨皮包入少许馅料，捏紧"},
                    {"step": 3, "content": "碗中放入紫菜、虾皮、蛋皮、香菜、生抽、盐、香油"},
                    {"step": 4, "content": "锅中烧水，放入馄饨"},
                    {"step": 5, "content": "煮至馄饨浮起"},
                    {"step": 6, "content": "连汤倒入碗中即可"}
                ],
                "description": "小馄饨是一道传统早餐，皮薄馅嫩，汤鲜味美。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "鲜美",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "汤圆",
                "cuisine_type": "甜品",
                "main_ingredients": ["糯米粉", "黑芝麻", "花生"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖", "猪油"],
                "steps": [
                    {"step": 1, "content": "黑芝麻、花生炒香磨碎，加糖、猪油拌匀成馅"},
                    {"step": 2, "content": "糯米粉加水和成面团"},
                    {"step": 3, "content": "面团分成小剂子，包入馅料"},
                    {"step": 4, "content": "搓圆成汤圆"},
                    {"step": 5, "content": "锅中烧水，放入汤圆"},
                    {"step": 6, "content": "煮至汤圆浮起即可"}
                ],
                "description": "汤圆是传统节日食品，软糯香甜，寓意团圆。具有补中益气、健脾养胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "甜",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "芝麻球",
                "cuisine_type": "甜品",
                "main_ingredients": ["糯米粉", "白芝麻", "红豆沙"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "糯米粉加糖水和成面团"},
                    {"step": 2, "content": "面团分成小剂子，包入红豆沙"},
                    {"step": 3, "content": "搓圆，滚上白芝麻"},
                    {"step": 4, "content": "油温五成热，放入芝麻球"},
                    {"step": 5, "content": "小火炸至金黄，边炸边按压使其膨胀"},
                    {"step": 6, "content": "捞出沥油即可"}
                ],
                "description": "芝麻球是传统甜品，外酥里糯，香甜可口。具有补中益气、健脾养胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "甜",
                "difficulty": "普通",
                "cooking_time": "30分钟",
                "calories": "320千卡/100g"
            },
            {
                "name": "炸糕",
                "cuisine_type": "甜品",
                "main_ingredients": ["糯米粉", "红豆沙"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "糯米粉加糖水和成面团"},
                    {"step": 2, "content": "面团分成小剂子，包入红豆沙"},
                    {"step": 3, "content": "按扁成饼状"},
                    {"step": 4, "content": "油温六成热，放入炸糕"},
                    {"step": 5, "content": "炸至两面金黄"},
                    {"step": 6, "content": "捞出沥油即可"}
                ],
                "description": "炸糕是传统甜品，外酥里糯，香甜可口。具有补中益气、健脾养胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "甜",
                "difficulty": "简单",
                "cooking_time": "30分钟",
                "calories": "300千卡/100g"
            },
            {
                "name": "驴打滚",
                "cuisine_type": "甜品",
                "main_ingredients": ["糯米粉", "红豆沙", "黄豆面"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "糯米粉加水和成面团，蒸熟"},
                    {"step": 2, "content": "案板上撒黄豆面，将糯米团擀薄"},
                    {"step": 3, "content": "铺上红豆沙"},
                    {"step": 4, "content": "卷起成圆柱形"},
                    {"step": 5, "content": "切成小段"},
                    {"step": 6, "content": "滚上黄豆面即可"}
                ],
                "description": "驴打滚是北京传统甜品，软糯香甜，豆香浓郁。具有补中益气、健脾养胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "甜",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "280千卡/100g"
            },
            {
                "name": "艾窝窝",
                "cuisine_type": "甜品",
                "main_ingredients": ["糯米", "芝麻", "核桃", "山楂"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "糯米蒸熟，捣成糯米团"},
                    {"step": 2, "content": "芝麻、核桃炒香切碎，加山楂糕、糖拌匀成馅"},
                    {"step": 3, "content": "糯米团分成小剂子，包入馅料"},
                    {"step": 4, "content": "搓圆"},
                    {"step": 5, "content": "滚上糯米粉"},
                    {"step": 6, "content": "即可食用"}
                ],
                "description": "艾窝窝是北京传统甜品，软糯香甜，馅料丰富。具有补中益气、健脾养胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "甜",
                "difficulty": "普通",
                "cooking_time": "50分钟",
                "calories": "260千卡/100g"
            },
            {
                "name": "豌豆黄",
                "cuisine_type": "甜品",
                "main_ingredients": ["豌豆"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "豌豆去皮，浸泡后煮熟"},
                    {"step": 2, "content": "将豌豆压成泥"},
                    {"step": 3, "content": "加糖，小火炒干水分"},
                    {"step": 4, "content": "倒入模具中抹平"},
                    {"step": 5, "content": "晾凉后放入冰箱冷藏"},
                    {"step": 6, "content": "凝固后切块即可"}
                ],
                "description": "豌豆黄是北京传统甜品，口感细腻，清甜爽口。具有清热解毒、健脾益气的功效。",
                "efficacy": ["清热", "补气"],
                "flavor": "甜",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "180千卡/100g"
            },
            {
                "name": "绿豆糕",
                "cuisine_type": "甜品",
                "main_ingredients": ["绿豆"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖", "油"],
                "steps": [
                    {"step": 1, "content": "绿豆浸泡后蒸熟"},
                    {"step": 2, "content": "将绿豆压成泥"},
                    {"step": 3, "content": "加糖、油，小火炒干水分"},
                    {"step": 4, "content": "晾凉后分成小份"},
                    {"step": 5, "content": "用模具压成型"},
                    {"step": 6, "content": "即可食用"}
                ],
                "description": "绿豆糕是传统甜品，口感细腻，清甜爽口。具有清热解毒、消暑止渴的功效。",
                "efficacy": ["清热", "消食"],
                "flavor": "甜",
                "difficulty": "普通",
                "cooking_time": "60分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "桂花糕",
                "cuisine_type": "甜品",
                "main_ingredients": ["糯米粉", "糖桂花"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "糯米粉加糖水和成面团"},
                    {"step": 2, "content": "将面团蒸熟"},
                    {"step": 3, "content": "晾凉后擀薄"},
                    {"step": 4, "content": "抹上糖桂花"},
                    {"step": 5, "content": "卷起切成小块"},
                    {"step": 6, "content": "撒上桂花即可"}
                ],
                "description": "桂花糕是传统甜品，软糯香甜，桂花香浓。具有补中益气、健脾养胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "甜",
                "difficulty": "普通",
                "cooking_time": "40分钟",
                "calories": "250千卡/100g"
            },
            {
                "name": "年糕",
                "cuisine_type": "家常菜",
                "main_ingredients": ["年糕", "白菜", "肉丝"],
                "auxiliary_ingredients": ["葱", "姜", "蒜"],
                "seasonings": ["生抽", "盐"],
                "steps": [
                    {"step": 1, "content": "年糕切片，白菜切丝，肉丝用料酒腌制"},
                    {"step": 2, "content": "锅中放油，炒香肉丝"},
                    {"step": 3, "content": "加入葱姜蒜爆香"},
                    {"step": 4, "content": "放入白菜翻炒"},
                    {"step": 5, "content": "放入年糕，加少许水焖煮"},
                    {"step": 6, "content": "加生抽、盐调味即可"}
                ],
                "description": "炒年糕是一道传统菜品，年糕软糯，配菜丰富。具有补中益气、健脾养胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "200千卡/100g"
            },
            {
                "name": "韩式炒年糕",
                "cuisine_type": "家常菜",
                "main_ingredients": ["年糕", "洋葱", "白菜", "胡萝卜"],
                "auxiliary_ingredients": ["葱", "蒜"],
                "seasonings": ["韩式辣椒酱", "生抽", "糖"],
                "steps": [
                    {"step": 1, "content": "年糕切段，洋葱、白菜、胡萝卜切丝"},
                    {"step": 2, "content": "锅中放油，炒香洋葱和蒜"},
                    {"step": 3, "content": "放入白菜和胡萝卜翻炒"},
                    {"step": 4, "content": "加入年糕和适量水"},
                    {"step": 5, "content": "加韩式辣椒酱、生抽、糖调味"},
                    {"step": 6, "content": "煮至汤汁浓稠即可"}
                ],
                "description": "韩式炒年糕是一道流行菜品，年糕软糯，甜辣可口。具有补中益气、健脾养胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "甜辣",
                "difficulty": "简单",
                "cooking_time": "20分钟",
                "calories": "220千卡/100g"
            },
            {
                "name": "八宝粥",
                "cuisine_type": "粥",
                "main_ingredients": ["大米", "红豆", "绿豆", "花生", "红枣", "桂圆", "莲子", "百合"],
                "auxiliary_ingredients": [],
                "seasonings": ["冰糖"],
                "steps": [
                    {"step": 1, "content": "所有食材洗净，豆类提前浸泡"},
                    {"step": 2, "content": "将所有食材放入锅中"},
                    {"step": 3, "content": "加足量水，大火烧开"},
                    {"step": 4, "content": "转小火煮1.5小时"},
                    {"step": 5, "content": "加冰糖调味"},
                    {"step": 6, "content": "继续煮10分钟即可"}
                ],
                "description": "八宝粥是一道养生粥品，营养丰富，软糯香甜。具有补气养血、健脾养胃的功效。",
                "efficacy": ["补气", "补血", "养胃"],
                "flavor": "甜",
                "difficulty": "简单",
                "cooking_time": "120分钟",
                "calories": "100千卡/100g"
            },
            {
                "name": "皮蛋瘦肉粥",
                "cuisine_type": "粥",
                "main_ingredients": ["大米", "皮蛋", "瘦肉"],
                "auxiliary_ingredients": ["葱", "姜", "香菜"],
                "seasonings": ["盐", "胡椒粉", "香油"],
                "steps": [
                    {"step": 1, "content": "大米洗净，加水煮成粥"},
                    {"step": 2, "content": "瘦肉切丝，用料酒、盐腌制"},
                    {"step": 3, "content": "皮蛋切丁"},
                    {"step": 4, "content": "粥煮好后放入肉丝和皮蛋"},
                    {"step": 5, "content": "加盐、胡椒粉调味"},
                    {"step": 6, "content": "撒葱花、香菜，淋香油即可"}
                ],
                "description": "皮蛋瘦肉粥是一道经典粥品，粥香浓郁，营养丰富。具有补中益气、滋养脾胃的功效。",
                "efficacy": ["补气", "养胃"],
                "flavor": "咸鲜",
                "difficulty": "简单",
                "cooking_time": "60分钟",
                "calories": "80千卡/100g"
            },
            {
                "name": "小米粥",
                "cuisine_type": "粥",
                "main_ingredients": ["小米"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "小米洗净"},
                    {"step": 2, "content": "锅中加水烧开"},
                    {"step": 3, "content": "放入小米，大火烧开"},
                    {"step": 4, "content": "转小火煮30分钟"},
                    {"step": 5, "content": "加糖调味"},
                    {"step": 6, "content": "即可食用"}
                ],
                "description": "小米粥是一道养生粥品，软糯香甜，易于消化。具有健脾养胃、安神助眠的功效。",
                "efficacy": ["养胃", "安神"],
                "flavor": "甜",
                "difficulty": "简单",
                "cooking_time": "40分钟",
                "calories": "50千卡/100g",
                "suitable_people": ["老人", "儿童", "胃病者"]
            },
            {
                "name": "南瓜粥",
                "cuisine_type": "粥",
                "main_ingredients": ["大米", "南瓜"],
                "auxiliary_ingredients": [],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "大米洗净，南瓜去皮切块"},
                    {"step": 2, "content": "锅中加水，放入大米和南瓜"},
                    {"step": 3, "content": "大火烧开"},
                    {"step": 4, "content": "转小火煮40分钟"},
                    {"step": 5, "content": "加糖调味"},
                    {"step": 6, "content": "即可食用"}
                ],
                "description": "南瓜粥是一道养生粥品，软糯香甜，营养丰富。具有健脾养胃、润肺益气的功效。",
                "efficacy": ["养胃", "补气"],
                "flavor": "甜",
                "difficulty": "简单",
                "cooking_time": "50分钟",
                "calories": "60千卡/100g"
            },
            {
                "name": "红薯粥",
                "cuisine_type": "粥",
                "main_ingredients": ["大米", "红薯"],
                "auxiliary_ingredients": [],
                "seasonings": [],
                "steps": [
                    {"step": 1, "content": "大米洗净，红薯去皮切块"},
                    {"step": 2, "content": "锅中加水，放入大米和红薯"},
                    {"step": 3, "content": "大火烧开"},
                    {"step": 4, "content": "转小火煮40分钟"},
                    {"step": 5, "content": "煮至红薯软烂"},
                    {"step": 6, "content": "即可食用"}
                ],
                "description": "红薯粥是一道养生粥品，软糯香甜，营养丰富。具有健脾养胃、润肠通便的功效。",
                "efficacy": ["养胃", "消食"],
                "flavor": "甜",
                "difficulty": "简单",
                "cooking_time": "50分钟",
                "calories": "70千卡/100g"
            },
            {
                "name": "山药粥",
                "cuisine_type": "粥",
                "main_ingredients": ["大米", "山药"],
                "auxiliary_ingredients": ["枸杞"],
                "seasonings": ["糖"],
                "steps": [
                    {"step": 1, "content": "大米洗净，山药去皮切块"},
                    {"step": 2, "content": "锅中加水，放入大米和山药"},
                    {"step": 3, "content": "大火烧开"},
                    {"step": 4, "content": "转小火煮40分钟"},
                    {"step": 5, "content": "加枸杞和糖"},
                    {"step": 6, "content": "继续煮5分钟即可"}
                ],
                "description": "山药粥是一道养生粥品，软糯香甜，营养丰富。具有健脾养胃、补肾益精的功效。",
                "efficacy": ["养胃", "补肾", "补气"],
                "flavor": "甜",
                "difficulty": "简单",
                "cooking_time": "50分钟",
                "calories": "60千卡/100g",
                "suitable_people": ["脾胃虚弱者", "老人", "儿童"]
            }
        ]
        
        for idx, recipe_data in enumerate(built_in_recipes):
            recipe_id = f"builtin_{idx:04d}"
            
            recipe = EnhancedRecipe(
                recipe_id=recipe_id,
                name=recipe_data["name"],
                cuisine_type=recipe_data.get("cuisine_type", "家常菜"),
                main_ingredients=recipe_data.get("main_ingredients", []),
                auxiliary_ingredients=recipe_data.get("auxiliary_ingredients", []),
                seasonings=recipe_data.get("seasonings", []),
                steps=recipe_data.get("steps", []),
                description=recipe_data.get("description", ""),
                image_url="",
                local_image_path="",
                source_url="",
                tags=[recipe_data.get("cuisine_type", "家常菜")],
                difficulty=recipe_data.get("difficulty", "普通"),
                cooking_time=recipe_data.get("cooking_time", ""),
                servings="",
                flavor=recipe_data.get("flavor", ""),
                nutrition={},
                efficacy=recipe_data.get("efficacy", []),
                suitable_people=recipe_data.get("suitable_people", []),
                taboos=[],
                tips=recipe_data.get("tips", []),
                calories=recipe_data.get("calories", ""),
                protein="",
                fat="",
                carbs="",
                source="builtin"
            )
            
            self.recipes.append(recipe)
            self.existing_ids.add(recipe_id)
        
        print(f"已加载 {len(built_in_recipes)} 条内置菜谱数据")
    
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
        print(f"失败: {len(self.failed_urls)} 条")
        print(f"保存到: {output_file}")
        
        if self.failed_urls:
            failed_file = self.output_dir / "failed_urls.json"
            with open(failed_file, 'w', encoding='utf-8') as f:
                json.dump(self.failed_urls, f, ensure_ascii=False, indent=2)
    
    def load_existing(self) -> List[EnhancedRecipe]:
        existing_file = self.output_dir / "enhanced_recipes.json"
        if existing_file.exists():
            with open(existing_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.recipes = [EnhancedRecipe(**r) for r in data]
                self.existing_ids = {r.recipe_id for r in self.recipes}
                print(f"已加载 {len(self.recipes)} 条现有数据")
        return self.recipes


def run_multi_source_spider():
    spider = MultiSourceSpider(output_dir="crawled_data", image_dir="images")
    spider.load_existing()
    
    spider.crawl_built_in_data()
    
    keywords = [
        "红烧肉", "宫保鸡丁", "水煮鱼", "麻婆豆腐", "回锅肉",
        "糖醋排骨", "鱼香肉丝", "剁椒鱼头", "东坡肉", "佛跳墙",
        "口水鸡", "辣子鸡", "毛血旺", "酸菜鱼", "水煮肉片",
        "银耳莲子汤", "红枣桂圆汤", "枸杞炖鸡汤", "山药排骨汤", "冰糖雪梨"
    ]
    
    try:
        spider.crawl_xiachufang(keywords, max_per_keyword=3)
    except Exception as e:
        print(f"下厨房爬取失败: {e}")
    
    try:
        spider.crawl_meishij(keywords, max_per_keyword=3)
    except Exception as e:
        print(f"美食杰爬取失败: {e}")
    
    spider.save_final()
    return spider.recipes


if __name__ == "__main__":
    run_multi_source_spider()
